"""Tests for consignment lifecycle, authenticity/valuation rules, private bills, earnings, and live updates."""
import io
from datetime import date, timedelta
from decimal import Decimal

from asgiref.sync import async_to_sync, sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from authenticity.models import AuthenticityCheck
from cart.models import Cart, CartItem
from catalog.models import Brand, Category, Product
from core.realtime import broadcast_user_consignment_update
from core.routing import websocket_urlpatterns
from orders.models import Order
from orders.services import change_order_status, place_order_from_cart
from valuation.models import ValuationOffer

from .models import ConsignmentItem, ConsignmentPhoto, SellerEarning
from .services import (
    ConsignmentError,
    create_catalog_product_from_consignment,
    mark_earning_paid,
    transition_item_status,
)

User = get_user_model()


def _img(name="photo.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), (200, 185, 160)).save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


class ConsignmentWorkflowTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(
            username="seller1", email="seller1@example.com", password="StrongUserPass!2026"
        )
        self.other = User.objects.create_user(
            username="other1", email="other1@example.com", password="StrongUserPass!2026"
        )
        self.staff = User.objects.create_superuser(
            username="staff1", email="staff1@example.com", password="StrongAdminPass!2026"
        )
        self.cat = Category.objects.create(name="Handbags", slug="handbags", is_active=True)
        self.brand = Brand.objects.create(name="Test House", slug="test-house", is_active=True)

    def _create_item_with_photos(self, count=3, with_bill=False):
        item = ConsignmentItem.objects.create(
            seller=self.seller,
            category=self.cat,
            brand=self.brand,
            title="Seller Leather Bag",
            description="Very gently used bag.",
            condition=Product.Condition.EXCELLENT,
            expected_price=Decimal("40000.00"),
            purchase_bill=SimpleUploadedFile("bill.pdf", b"%PDF-1.4 sample", content_type="application/pdf")
            if with_bill
            else None,
        )
        for i in range(count):
            ConsignmentPhoto.objects.create(item=item, image=_img(f"p{i}.jpg"))
        return item

    def test_requires_3_to_8_photos_to_submit(self):
        item = self._create_item_with_photos(count=2)
        with self.assertRaises(ConsignmentError):
            transition_item_status(item, ConsignmentItem.Status.SUBMITTED, actor=self.seller)

    def test_full_lifecycle_listing_once_and_earnings_on_delivery(self):
        item = self._create_item_with_photos(count=3, with_bill=True)
        transition_item_status(item, ConsignmentItem.Status.SUBMITTED, actor=self.seller)
        transition_item_status(item, ConsignmentItem.Status.UNDER_REVIEW, actor=self.staff)
        transition_item_status(item, ConsignmentItem.Status.AUTHENTICITY_CHECK, actor=self.staff)

        # Reject without reason must fail.
        with self.assertRaises(ConsignmentError):
            transition_item_status(item, ConsignmentItem.Status.REJECTED, actor=self.staff, note="")

        AuthenticityCheck.objects.create(
            item=item, result=AuthenticityCheck.Result.PASS, notes="Verified manually.", checked_by=self.staff
        )
        ValuationOffer.objects.create(
            item=item,
            suggested_price=Decimal("50000.00"),
            commission_percent=Decimal("20.00"),
            offer_expires_at=date.today() + timedelta(days=7),
            offered_by=self.staff,
        )
        transition_item_status(item, ConsignmentItem.Status.PRICE_OFFERED, actor=self.staff)

        # Seller sees payout preview before accepting.
        self.client.force_login(self.seller)
        detail = self.client.get(reverse("consignments:detail", args=[item.pk]))
        self.assertContains(detail, "40000")
        self.assertContains(detail, "Accept Offer")

        transition_item_status(item, ConsignmentItem.Status.ACCEPTED, actor=self.seller)

        product = create_catalog_product_from_consignment(item, actor=self.staff)
        self.assertEqual(product.price, Decimal("50000.00"))

        # Cannot create a second product from the same item.
        with self.assertRaises(ConsignmentError):
            create_catalog_product_from_consignment(item, actor=self.staff)

        # Seller cannot withdraw after Listed.
        self.client.post(reverse("consignments:withdraw", args=[item.pk]))
        item.refresh_from_db()
        self.assertEqual(item.status, ConsignmentItem.Status.LISTED)

        # Buy and deliver -> creates SellerEarning automatically.
        cart, _ = Cart.objects.get_or_create(user=self.other)
        CartItem.objects.create(cart=cart, product=product)
        order = place_order_from_cart(
            user=self.other,
            cart=cart,
            address_data={
                "label": "Home",
                "full_name": "Buyer",
                "phone": "9876543210",
                "street": "1 St",
                "city": "Mumbai",
                "state": "MH",
                "pincode": "400001",
            },
            idempotency_key="consign-buy-1",
        )
        change_order_status(order, Order.Status.CONFIRMED)
        change_order_status(order, Order.Status.SHIPPED)
        change_order_status(order, Order.Status.DELIVERED)

        item.refresh_from_db()
        self.assertEqual(item.status, ConsignmentItem.Status.SOLD)
        earning = SellerEarning.objects.get(item=item)
        self.assertEqual(earning.commission_amount, Decimal("10000.00"))
        self.assertEqual(earning.seller_amount, Decimal("40000.00"))

        mark_earning_paid(earning)
        earning.refresh_from_db()
        self.assertEqual(earning.status, SellerEarning.PayoutStatus.PAID)

    def test_failed_authenticity_blocks_listing(self):
        item = self._create_item_with_photos(count=3)
        transition_item_status(item, ConsignmentItem.Status.SUBMITTED, actor=self.seller)
        transition_item_status(item, ConsignmentItem.Status.UNDER_REVIEW, actor=self.staff)
        transition_item_status(item, ConsignmentItem.Status.AUTHENTICITY_CHECK, actor=self.staff)
        AuthenticityCheck.objects.create(
            item=item, result=AuthenticityCheck.Result.FAIL, notes="Failed stitching check.", checked_by=self.staff
        )
        ValuationOffer.objects.create(item=item, suggested_price=Decimal("30000.00"))
        transition_item_status(item, ConsignmentItem.Status.PRICE_OFFERED, actor=self.staff)
        transition_item_status(item, ConsignmentItem.Status.ACCEPTED, actor=self.seller)

        with self.assertRaises(ConsignmentError):
            create_catalog_product_from_consignment(item, actor=self.staff)

    def test_private_bill_and_cross_user_protection(self):
        item = self._create_item_with_photos(count=3, with_bill=True)

        # Other user cannot open item detail or bill.
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("consignments:detail", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("consignments:bill", args=[item.pk])).status_code, 403)

        # Owner and staff can open bill.
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(reverse("consignments:bill", args=[item.pk])).status_code, 200)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("consignments:bill", args=[item.pk])).status_code, 200)

    def test_private_consignment_websocket_isolation(self):
        async def run_test():
            app = URLRouter(websocket_urlpatterns)
            anon = WebsocketCommunicator(app, "/ws/my-consignments/")
            ok, code = await anon.connect()
            self.assertFalse(ok)
            self.assertEqual(code, 4401)

            comm = WebsocketCommunicator(app, "/ws/my-consignments/")
            comm.scope["user"] = self.seller
            ok_s, _ = await comm.connect()
            self.assertTrue(ok_s)

            await sync_to_async(broadcast_user_consignment_update)(self.other.id, 99, "listed")
            await sync_to_async(broadcast_user_consignment_update)(self.seller.id, 42, "price_offered")

            msg = await comm.receive_json_from()
            self.assertEqual(msg["item_id"], 42)
            self.assertEqual(msg["status"], "price_offered")
            await comm.disconnect()

        async_to_sync(run_test)()
