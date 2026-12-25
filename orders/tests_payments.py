"""Mocked tests for Razorpay Test Mode payments, webhooks, expiry, late payments, and refunds."""
import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Address
from cart.models import Cart, CartItem
from catalog.models import Brand, Category, Product

from .models import Order, Payment, WebhookEvent
from .razorpay_service import (
    PaymentError,
    mark_payment_failed,
    refund_paid_payment,
    verify_and_mark_paid,
)
from .services import place_order_from_cart

User = get_user_model()

TEST_RZP_SETTINGS = {
    "RAZORPAY_KEY_ID": "rzp_test_dummykey123",
    "RAZORPAY_KEY_SECRET": "dummy_secret_value",
    "RAZORPAY_WEBHOOK_SECRET": "dummy_webhook_secret",
}


@override_settings(**TEST_RZP_SETTINGS)
class RazorpayPaymentTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="payer", email="payer@example.com", password="StrongUserPass!2026", first_name="Payer"
        )
        self.addr = Address.objects.create(
            user=self.user,
            label="Home",
            full_name="Payer",
            phone="9876543210",
            street="10 MG Road",
            city="Mumbai",
            state="Maharashtra",
            pincode="400001",
            is_default=True,
        )
        self.cat = Category.objects.create(name="Watches", slug="watches", is_active=True)
        self.brand = Brand.objects.create(name="Test Watch", slug="test-watch", is_active=True)
        self.product = Product.objects.create(
            name="Test Watch 1",
            category=self.cat,
            brand=self.brand,
            description="Classic watch.",
            price=Decimal("10000.00"),
            condition=Product.Condition.EXCELLENT,
            status=Product.Status.AVAILABLE,
        )
        self.cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(cart=self.cart, product=self.product)
        self.order = place_order_from_cart(
            user=self.user,
            cart=self.cart,
            address_data={
                "label": self.addr.label,
                "full_name": self.addr.full_name,
                "phone": self.addr.phone,
                "street": self.addr.street,
                "city": self.addr.city,
                "state": self.addr.state,
                "pincode": self.addr.pincode,
            },
            idempotency_key="online-key-1",
            payment_method=Order.PaymentMethod.ONLINE,
        )
        self.payment = Payment.objects.create(
            order=self.order,
            razorpay_order_id="order_test_123",
            amount_paise=self.order.amount_paise,
            currency="INR",
            status=Payment.Status.CREATED,
        )

    @patch("orders.razorpay_service.razorpay.Client")
    def test_payment_success_and_never_reverts_to_failed(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client.utility.verify_payment_signature.return_value = None
        mock_client_cls.return_value = mock_client

        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("orders:verify_payment", args=[self.order.order_number]),
            {
                "razorpay_order_id": "order_test_123",
                "razorpay_payment_id": "pay_test_999",
                "razorpay_signature": "valid_sig",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(self.payment.status, Payment.Status.PAID)

        # A Paid order must NEVER change back to Failed.
        mark_payment_failed("order_test_123", reason="late failure")
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)

    @patch("orders.razorpay_service.razorpay.Client")
    def test_wrong_signature_rejected(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client.utility.verify_payment_signature.side_effect = Exception("bad sig")
        mock_client_cls.return_value = mock_client

        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("orders:verify_payment", args=[self.order.order_number]),
            {
                "razorpay_order_id": "order_test_123",
                "razorpay_payment_id": "pay_bad",
                "razorpay_signature": "wrong_sig",
            },
            follow=True,
        )
        self.assertContains(resp, "Payment Failed")
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.FAILED)

    def test_wrong_amount_rejected(self):
        with self.assertRaises(PaymentError):
            verify_and_mark_paid(
                razorpay_order_id="order_test_123",
                razorpay_payment_id="pay_test_1",
                razorpay_signature="",
                paid_amount_paise=500,  # Wrong amount!
                verify_signature=False,
            )

    def test_pending_and_failed_pages_offer_retry(self):
        self.client.force_login(self.user)
        pending = self.client.get(reverse("orders:payment_pending", args=[self.order.order_number]))
        self.assertContains(pending, "Complete Payment")
        failed = self.client.get(reverse("orders:payment_failed", args=[self.order.order_number]))
        self.assertContains(failed, "Retry Payment")

    @patch("orders.razorpay_service.razorpay.Client")
    def test_webhook_captured_and_duplicate_ignored(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client.utility.verify_webhook_signature.return_value = None
        mock_client_cls.return_value = mock_client

        body = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_wh_1",
                            "order_id": "order_test_123",
                            "amount": self.order.amount_paise,
                        }
                    }
                },
            }
        )
        resp1 = self.client.post(
            reverse("orders:razorpay_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE="valid",
            HTTP_X_RAZORPAY_EVENT_ID="evt_001",
        )
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp1.json()["status"], "ok")
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)

        # Repeated delivery must be ignored safely.
        resp2 = self.client.post(
            reverse("orders:razorpay_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE="valid",
            HTTP_X_RAZORPAY_EVENT_ID="evt_001",
        )
        self.assertEqual(resp2.json()["status"], "duplicate_ignored")
        self.assertEqual(WebhookEvent.objects.count(), 1)

    def test_expired_reservation_released_and_late_payment_marks_refund_needed(self):
        self.order.reservation_expires_at = timezone.now() - timedelta(minutes=1)
        self.order.save()

        call_command("release_expired_reservations")
        self.order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self.product.status, Product.Status.AVAILABLE)

        # Simulate someone else buying the product before late money arrives.
        self.product.status = Product.Status.SOLD
        self.product.save()

        verify_and_mark_paid(
            razorpay_order_id="order_test_123",
            razorpay_payment_id="pay_late_1",
            razorpay_signature="",
            paid_amount_paise=self.order.amount_paise,
            verify_signature=False,
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.REFUND_NEEDED)

    @patch("orders.razorpay_service.razorpay.Client")
    def test_refund_paid_payment_only_once(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client.payment.refund.return_value = {"id": "rfnd_test_1"}
        mock_client_cls.return_value = mock_client

        verify_and_mark_paid(
            razorpay_order_id="order_test_123",
            razorpay_payment_id="pay_ref_1",
            razorpay_signature="",
            paid_amount_paise=self.order.amount_paise,
            verify_signature=False,
        )
        self.payment.refresh_from_db()
        refunded = refund_paid_payment(self.payment)
        self.assertEqual(refunded.status, Payment.Status.REFUNDED)
        self.assertEqual(refunded.refund_id, "rfnd_test_1")

        # Second refund must be rejected.
        with self.assertRaises(PaymentError):
            refund_paid_payment(refunded)
