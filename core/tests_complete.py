"""Tests for About/FAQ/Policies, live Support Chat, AJAX cart, and Chart.js Admin Dashboard API."""
from decimal import Decimal

from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Brand, Category, Product
from core.routing import websocket_urlpatterns
from orders.models import Order

from .models import ChatConversation, ChatMessage

User = get_user_model()


class CompleteFeatureTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="chatu1", email="chatu1@example.com", password="StrongUserPass!2026"
        )
        self.other = User.objects.create_user(
            username="chatu2", email="chatu2@example.com", password="StrongUserPass!2026"
        )
        self.staff = User.objects.create_superuser(
            username="dashstaff", email="dashstaff@example.com", password="StrongAdminPass!2026"
        )
        self.cat = Category.objects.create(name="Bags", slug="bags", is_active=True)
        self.brand = Brand.objects.create(name="Test Co", slug="test-co", is_active=True)
        self.product = Product.objects.create(
            name="AJAX Bag",
            category=self.cat,
            brand=self.brand,
            description="Bag.",
            price=Decimal("12000.00"),
            condition=Product.Condition.EXCELLENT,
            status=Product.Status.AVAILABLE,
        )

    def test_info_and_sample_policy_pages(self):
        for route in ["core:about", "core:faq"]:
            self.assertEqual(self.client.get(reverse(route)).status_code, 200)
        for route in ["core:privacy", "core:terms", "core:returns"]:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, "Sample Policy Text")

    def test_ajax_cart_add_and_remove(self):
        add_resp = self.client.post(
            reverse("cart:add", args=[self.product.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertEqual(add_resp.json()["cart_count"], 1)

        rem_resp = self.client.post(
            reverse("cart:remove", args=[self.product.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(rem_resp.status_code, 200)
        self.assertEqual(rem_resp.json()["cart_count"], 0)

    def test_chat_privacy_and_websocket(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("core:chat_create"),
            {"subject": "Order help", "message": "Hello, I need help."},
        )
        conv = ChatConversation.objects.get(user=self.user)
        self.assertEqual(ChatMessage.objects.filter(conversation=conv).count(), 1)

        # Other user cannot view chat.
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("core:chat_detail", args=[conv.pk])).status_code, 403)

        # WebSocket blocks anonymous & other user, allows owner.
        async def run_ws():
            app = URLRouter(websocket_urlpatterns)
            c_other = WebsocketCommunicator(app, f"/ws/chat/{conv.pk}/")
            c_other.scope["user"] = self.other
            ok_o, code_o = await c_other.connect()
            self.assertFalse(ok_o)
            self.assertEqual(code_o, 4403)

            c_owner = WebsocketCommunicator(app, f"/ws/chat/{conv.pk}/")
            c_owner.scope["user"] = self.user
            ok_u, _ = await c_owner.connect()
            self.assertTrue(ok_u)
            await c_owner.send_json_to({"message": "Live message test"})
            msg = await c_owner.receive_json_from()
            self.assertEqual(msg["text"], "Live message test")
            await c_owner.disconnect()

        async_to_sync(run_ws)()

    def test_admin_dashboard_stats_permissions_and_paid_revenue_only(self):
        Order.objects.create(
            user=self.user,
            status=Order.Status.CONFIRMED,
            payment_method=Order.PaymentMethod.ONLINE,
            payment_status=Order.PaymentStatus.PAID,
            total_amount=Decimal("5000.00"),
            shipping_full_name="U",
            shipping_phone="9876543210",
            shipping_street="1 St",
            shipping_city="Mumbai",
            shipping_state="MH",
            shipping_pincode="400001",
        )
        Order.objects.create(
            user=self.user,
            status=Order.Status.CANCELLED,
            payment_method=Order.PaymentMethod.ONLINE,
            payment_status=Order.PaymentStatus.REFUNDED,
            total_amount=Decimal("9999.00"),
            shipping_full_name="U",
            shipping_phone="9876543210",
            shipping_street="1 St",
            shipping_city="Mumbai",
            shipping_state="MH",
            shipping_pincode="400001",
        )

        # Normal user denied.
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("core:admin_dashboard_stats")).status_code, 403)

        # Staff sees ONLY paid non-refunded revenue (5000, NOT 14999).
        self.client.force_login(self.staff)
        resp = self.client.get(reverse("core:admin_dashboard_stats"), {"days": 30})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["cards"]["revenue"], 5000.0)
