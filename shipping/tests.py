"""Tests for shipping charges, PIN codes, tracking links, order/seller shipments, and COD paid sync."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from cart.models import Cart, CartItem
from catalog.models import Brand, Category, Product
from consignments.models import ConsignmentItem
from orders.models import Order
from orders.services import OrderError, place_order_from_cart

from .models import (
    ConsignmentShipment,
    OrderShipment,
    OrderShipmentHistory,
    ServiceablePincode,
    ShippingSettings,
    validate_safe_tracking_url,
)
from .services import (
    ShippingError,
    calculate_shipping_charge,
    is_pincode_serviceable,
    mark_consignment_received,
    update_order_shipment_status,
)

User = get_user_model()


class ShippingFeatureTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="shipbuyer", email="shipbuyer@example.com", password="StrongUserPass!2026"
        )
        self.other = User.objects.create_user(
            username="otherbuyer", email="otherbuyer@example.com", password="StrongUserPass!2026"
        )
        self.staff = User.objects.create_superuser(
            username="shipstaff", email="shipstaff@example.com", password="StrongAdminPass!2026"
        )
        self.cat = Category.objects.create(name="Shoes", slug="shoes", is_active=True)
        self.brand = Brand.objects.create(name="Test Brand", slug="test-brand", is_active=True)
        self.item = Product.objects.create(
            name="Leather Loafers",
            category=self.cat,
            brand=self.brand,
            description="Classic loafers.",
            price=Decimal("1000.00"),
            condition=Product.Condition.EXCELLENT,
            status=Product.Status.AVAILABLE,
        )

    def test_tracking_url_allows_only_http_or_https(self):
        validate_safe_tracking_url("https://example.com/track/123")
        validate_safe_tracking_url("http://example.com/track/123")
        for bad in ["javascript:alert(1)", "ftp://example.com/file", "not-a-url"]:
            with self.assertRaises(ValidationError):
                validate_safe_tracking_url(bad)

    def test_shipping_charge_pincode_and_order_snapshot(self):
        cfg = ShippingSettings.load()
        cfg.flat_charge = Decimal("250.00")
        cfg.free_shipping_above = Decimal("5000.00")
        cfg.save()

        self.assertEqual(calculate_shipping_charge(Decimal("1000.00")), Decimal("250.00"))
        self.assertEqual(calculate_shipping_charge(Decimal("6000.00")), Decimal("0.00"))

        ServiceablePincode.objects.create(pincode="400001", city="Mumbai", state="MH", is_active=True)
        self.assertTrue(is_pincode_serviceable("400001"))
        self.assertFalse(is_pincode_serviceable("110001"))

        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.item)

        # Unserviceable PIN blocked.
        with self.assertRaises(OrderError):
            place_order_from_cart(
                self.user,
                cart,
                {"label": "Home", "full_name": "B", "phone": "9876543210", "street": "1 St", "city": "Delhi", "state": "DL", "pincode": "110001"},
                "pin-fail",
            )

        # Serviceable PIN includes charge in order total and Razorpay amount_paise.
        order = place_order_from_cart(
            self.user,
            cart,
            {"label": "Home", "full_name": "B", "phone": "9876543210", "street": "1 St", "city": "Mumbai", "state": "MH", "pincode": "400001"},
            "pin-ok",
            payment_method=Order.PaymentMethod.ONLINE,
        )
        self.assertEqual(order.shipping_charge, Decimal("250.00"))
        self.assertEqual(order.total_amount, Decimal("1250.00"))
        self.assertEqual(order.amount_paise, 125000)

        # Changing settings later must NOT change old order's charge.
        cfg.flat_charge = Decimal("999.00")
        cfg.save()
        order.refresh_from_db()
        self.assertEqual(order.shipping_charge, Decimal("250.00"))

    def test_unpaid_online_blocked_and_cod_delivered_marks_paid(self):
        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.item)
        online_order = place_order_from_cart(
            self.user,
            cart,
            {"label": "Home", "full_name": "B", "phone": "9876543210", "street": "1 St", "city": "Mumbai", "state": "MH", "pincode": "400001"},
            "online-ship-block",
            payment_method=Order.PaymentMethod.ONLINE,
        )
        ship_online = OrderShipment.objects.create(order=online_order)
        with self.assertRaises(ShippingError):
            update_order_shipment_status(ship_online, OrderShipment.Status.SHIPPED, actor=self.staff)

        # Now COD order can ship and Delivery marks it Paid.
        item2 = Product.objects.create(
            name="COD Bag",
            category=self.cat,
            brand=self.brand,
            description="Bag.",
            price=Decimal("2000.00"),
            condition=Product.Condition.GOOD,
            status=Product.Status.AVAILABLE,
        )
        CartItem.objects.create(cart=cart, product=item2)
        cod_order = place_order_from_cart(
            self.user,
            cart,
            {"label": "Home", "full_name": "B", "phone": "9876543210", "street": "1 St", "city": "Mumbai", "state": "MH", "pincode": "400001"},
            "cod-ship-ok",
            payment_method=Order.PaymentMethod.COD,
        )
        ship_cod = OrderShipment.objects.create(order=cod_order)
        update_order_shipment_status(ship_cod, OrderShipment.Status.PACKED, actor=self.staff, note="Packed safely.")
        update_order_shipment_status(ship_cod, OrderShipment.Status.SHIPPED, actor=self.staff, note="Handed to courier.")
        update_order_shipment_status(ship_cod, OrderShipment.Status.DELIVERED, actor=self.staff, note="Delivered.")

        cod_order.refresh_from_db()
        self.assertEqual(cod_order.status, Order.Status.DELIVERED)
        self.assertEqual(cod_order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(OrderShipmentHistory.objects.filter(shipment=ship_cod).count(), 3)

    def test_seller_inbound_shipping_privacy_and_received(self):
        c_item = ConsignmentItem.objects.create(
            seller=self.user,
            category=self.cat,
            brand=self.brand,
            title="Seller Shoes",
            description="Clean shoes.",
            condition=Product.Condition.EXCELLENT,
            expected_price=Decimal("5000.00"),
            status=ConsignmentItem.Status.SUBMITTED,
        )
        # Other user cannot open dispatch form.
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("shipping:seller_dispatch", args=[c_item.pk])).status_code, 404)

        # Owner saves tracking info.
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("shipping:seller_dispatch", args=[c_item.pk]),
            {
                "courier_name": "BlueDart",
                "tracking_number": "BD123456",
                "tracking_url": "https://example.com/track/BD123456",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        ship = ConsignmentShipment.objects.get(item=c_item)
        self.assertEqual(ship.status, ConsignmentShipment.Status.SENT)

        mark_consignment_received(ship)
        ship.refresh_from_db()
        self.assertEqual(ship.status, ConsignmentShipment.Status.RECEIVED)
