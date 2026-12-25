"""Tests for shopping cart, login merge, checkout, concurrency safety, status rules, and live WebSockets."""
from decimal import Decimal

from asgiref.sync import async_to_sync, sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address, WishlistItem
from cart.models import Cart, CartItem
from catalog.models import Brand, Category, Product
from core.realtime import broadcast_user_order_update
from core.routing import websocket_urlpatterns

from .models import Order
from .services import OrderError, change_order_status, place_order_from_cart

User = get_user_model()


class CartAndOrdersTests(TestCase):
    def setUp(self):
        self.password = "StrongUserPass!2026"
        self.user1 = User.objects.create_user(
            username="buyer1", email="buyer1@example.com", password=self.password, first_name="Buyer One"
        )
        self.user2 = User.objects.create_user(
            username="buyer2", email="buyer2@example.com", password=self.password, first_name="Buyer Two"
        )
        self.addr1 = Address.objects.create(
            user=self.user1,
            label="Home",
            full_name="Buyer One",
            phone="9876543210",
            street="1 Main St",
            city="Mumbai",
            state="Maharashtra",
            pincode="400001",
            is_default=True,
        )
        self.cat = Category.objects.create(name="Handbags", slug="handbags", is_active=True)
        self.brand = Brand.objects.create(name="Test House", slug="test-house", is_active=True)
        self.bag = Product.objects.create(
            name="Classic Bag",
            category=self.cat,
            brand=self.brand,
            description="Leather bag.",
            price=Decimal("30000.00"),
            condition=Product.Condition.EXCELLENT,
            status=Product.Status.AVAILABLE,
        )
        self.reserved_bag = Product.objects.create(
            name="Reserved Bag",
            category=self.cat,
            brand=self.brand,
            description="Already reserved.",
            price=Decimal("40000.00"),
            condition=Product.Condition.GOOD,
            status=Product.Status.RESERVED,
        )

    def test_cart_only_allows_available_and_qty_one(self):
        self.client.post(reverse("cart:add", args=[self.bag.pk]))
        self.client.post(reverse("cart:add", args=[self.bag.pk]))
        self.assertEqual(CartItem.objects.filter(product=self.bag).count(), 1)

        # Reserved product cannot be added.
        self.client.post(reverse("cart:add", args=[self.reserved_bag.pk]))
        self.assertEqual(CartItem.objects.filter(product=self.reserved_bag).count(), 0)

    def test_guest_cart_merges_on_login(self):
        self.client.post(reverse("cart:add", args=[self.bag.pk]))
        self.client.post(
            reverse("accounts:login"),
            {"email": "buyer1@example.com", "password": self.password},
        )
        user_cart = Cart.objects.get(user=self.user1)
        self.assertTrue(user_cart.items.filter(product=self.bag).exists())

    def test_move_cart_item_to_wishlist(self):
        self.client.force_login(self.user1)
        self.client.post(reverse("cart:add", args=[self.bag.pk]))
        self.client.post(reverse("cart:move_to_wishlist", args=[self.bag.pk]))
        self.assertEqual(CartItem.objects.filter(cart__user=self.user1).count(), 0)
        self.assertEqual(WishlistItem.objects.filter(user=self.user1, product=self.bag).count(), 1)

    def test_checkout_reserves_item_saves_snapshot_and_blocks_double_click(self):
        self.client.force_login(self.user1)
        self.client.post(reverse("cart:add", args=[self.bag.pk]))
        payload = {"address_id": str(self.addr1.pk), "idempotency_key": "same-key-123"}
        resp = self.client.post(reverse("orders:checkout"), payload, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Order.objects.count(), 1)

        order = Order.objects.first()
        self.assertEqual(order.total_amount, Decimal("30000.00"))
        self.bag.refresh_from_db()
        self.assertEqual(self.bag.status, Product.Status.RESERVED)

        # Calling place_order_from_cart again with same key returns same order (no duplicate).
        same_order = place_order_from_cart(
            user=self.user1,
            cart=Cart.objects.get(user=self.user1),
            address_data={
                "label": self.addr1.label,
                "full_name": self.addr1.full_name,
                "phone": self.addr1.phone,
                "street": self.addr1.street,
                "city": self.addr1.city,
                "state": self.addr1.state,
                "pincode": self.addr1.pincode,
            },
            idempotency_key="same-key-123",
        )
        self.assertEqual(same_order.pk, order.pk)

        # Changing product & address later must not change saved order snapshot.
        self.bag.name = "Renamed Bag"
        self.bag.price = Decimal("99999.00")
        self.bag.save()
        self.addr1.city = "Delhi"
        self.addr1.save()
        order.refresh_from_db()
        item = order.items.first()
        self.assertEqual(item.product_name, "Classic Bag")
        self.assertEqual(item.price, Decimal("30000.00"))
        self.assertEqual(order.shipping_city, "Mumbai")

    def test_two_users_cannot_buy_same_product(self):
        cart1, _ = Cart.objects.get_or_create(user=self.user1)
        cart2, _ = Cart.objects.get_or_create(user=self.user2)
        CartItem.objects.create(cart=cart1, product=self.bag)
        CartItem.objects.create(cart=cart2, product=self.bag)

        addr_data = {
            "label": "Home",
            "full_name": "Buyer",
            "phone": "9876543210",
            "street": "1 St",
            "city": "Mumbai",
            "state": "MH",
            "pincode": "400001",
        }
        place_order_from_cart(self.user1, cart1, addr_data, "key-user-1")
        with self.assertRaises(OrderError):
            place_order_from_cart(self.user2, cart2, addr_data, "key-user-2")

        self.assertEqual(Order.objects.count(), 1)

    def test_cancel_and_status_transitions_and_cross_user_blocked(self):
        cart1, _ = Cart.objects.get_or_create(user=self.user1)
        CartItem.objects.create(cart=cart1, product=self.bag)
        addr_data = {
            "label": "Home",
            "full_name": "Buyer One",
            "phone": "9876543210",
            "street": "1 St",
            "city": "Mumbai",
            "state": "MH",
            "pincode": "400001",
        }
        order = place_order_from_cart(self.user1, cart1, addr_data, "key-trans")

        # User 2 cannot open or cancel User 1's order.
        self.client.force_login(self.user2)
        self.assertEqual(self.client.get(reverse("orders:detail", args=[order.order_number])).status_code, 404)
        self.assertEqual(self.client.post(reverse("orders:cancel", args=[order.order_number])).status_code, 404)

        # User 1 cancels before shipped -> product becomes Available again.
        self.client.force_login(self.user1)
        self.client.post(reverse("orders:cancel", args=[order.order_number]))
        order.refresh_from_db()
        self.bag.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.bag.status, Product.Status.AVAILABLE)

        # New order -> Confirmed -> Shipped -> Delivered marks product Sold.
        CartItem.objects.create(cart=cart1, product=self.bag)
        order2 = place_order_from_cart(self.user1, cart1, addr_data, "key-trans-2")
        with self.assertRaises(OrderError):
            change_order_status(order2, Order.Status.DELIVERED)  # Invalid jump.

        change_order_status(order2, Order.Status.CONFIRMED)
        change_order_status(order2, Order.Status.SHIPPED)
        with self.assertRaises(OrderError):
            change_order_status(order2, Order.Status.CANCELLED, by_user=True)  # Cannot cancel after shipped.

        change_order_status(order2, Order.Status.DELIVERED)
        self.bag.refresh_from_db()
        self.assertEqual(self.bag.status, Product.Status.SOLD)

    def test_private_user_order_websocket_isolation(self):
        async def run_test():
            application = URLRouter(websocket_urlpatterns)

            # Anonymous rejected.
            anon = WebsocketCommunicator(application, "/ws/my-orders/")
            ok, code = await anon.connect()
            self.assertFalse(ok)
            self.assertEqual(code, 4401)

            # User 1 connects and receives only their own update.
            comm1 = WebsocketCommunicator(application, "/ws/my-orders/")
            comm1.scope["user"] = self.user1
            ok1, _ = await comm1.connect()
            self.assertTrue(ok1)

            await sync_to_async(broadcast_user_order_update)(self.user2.id, "TCV-OTHER", "shipped")
            await sync_to_async(broadcast_user_order_update)(self.user1.id, "TCV-MINE", "confirmed")

            msg = await comm1.receive_json_from()
            self.assertEqual(msg["order_number"], "TCV-MINE")
            self.assertEqual(msg["status"], "confirmed")
            await comm1.disconnect()

        async_to_sync(run_test)()
