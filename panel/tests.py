"""Tests for self-contained /panel/ CRUD, permissions, zero /admin/ links, conflict 409, and soft-delete."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from catalog.models import Brand, Category, Product
from orders.models import Order, OrderItem

User = get_user_model()


class PanelAccessAndCRUDTests(TestCase):
    def setUp(self):
        cache.clear()
        self.pw = "StrongPass!2026"
        self.normal = User.objects.create_user(username="norm", email="norm@example.com", password=self.pw)
        self.super = User.objects.create_superuser(username="sup", email="sup@example.com", password=self.pw)
        self.cat = Category.objects.create(name="Bags", slug="bags", is_active=True)
        self.brand = Brand.objects.create(name="House", slug="house", is_active=True)

    def test_guest_redirect_and_ajax_401_and_normal_user_403(self):
        guest = self.client.get(reverse("panel:dashboard"))
        self.assertEqual(guest.status_code, 302)
        self.assertIn("/panel/login/", guest["Location"])

        ajax_guest = self.client.get(reverse("panel:dashboard"), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(ajax_guest.status_code, 401)

        self.client.force_login(self.normal)
        self.assertEqual(self.client.get(reverse("panel:dashboard")).status_code, 403)

    def test_panel_pages_contain_zero_django_admin_links(self):
        self.client.force_login(self.super)
        for name in [
            "panel:dashboard",
            "panel:products",
            "panel:product_add",
            "panel:categories",
            "panel:brands",
            "panel:orders",
            "panel:payments",
            "panel:shipping",
            "panel:consignments",
            "panel:messages",
            "panel:chats",
            "panel:users",
            "panel:content",
        ]:
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, name)
            self.assertNotContains(resp, 'href="/admin/', msg_prefix=f"{name} leaked /admin/ link")

    def test_ajax_product_add_conflict_409_and_safe_soft_delete(self):
        self.client.force_login(self.super)
        add = self.client.post(
            reverse("panel:product_add"),
            {
                "name": "Panel Bag",
                "category": self.cat.pk,
                "brand": self.brand.pk,
                "description": "Added via panel.",
                "price": "15000.00",
                "condition": Product.Condition.EXCELLENT,
                "status": Product.Status.AVAILABLE,
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(add.status_code, 200)
        self.assertTrue(add.json()["ok"])
        prod = Product.objects.get(name="Panel Bag")

        # Stale updated_at triggers 409 Conflict (never silently overwrites).
        conflict = self.client.post(
            reverse("panel:product_edit", args=[prod.pk]),
            {
                "_updated_at": "2020-01-01T00:00:00+00:00",
                "name": "Overwritten",
                "category": self.cat.pk,
                "brand": self.brand.pk,
                "description": "Stale.",
                "price": "15000.00",
                "condition": Product.Condition.EXCELLENT,
                "status": Product.Status.AVAILABLE,
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(conflict.status_code, 409)

        # Link product to an order -> delete must mark Draft instead of deleting row.
        order = Order.objects.create(
            user=self.normal,
            total_amount=Decimal("15000.00"),
            shipping_full_name="N",
            shipping_phone="9876543210",
            shipping_street="1 St",
            shipping_city="Mumbai",
            shipping_state="MH",
            shipping_pincode="400001",
        )
        OrderItem.objects.create(
            order=order,
            product=prod,
            product_name=prod.name,
            brand_name=self.brand.name,
            category_name=self.cat.name,
            condition_label="Excellent",
            price=prod.price,
        )
        del_resp = self.client.post(
            reverse("panel:product_delete", args=[prod.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(del_resp.status_code, 200)
        prod.refresh_from_db()
        self.assertEqual(prod.status, Product.Status.DRAFT)
