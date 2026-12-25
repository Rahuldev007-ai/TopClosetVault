"""Tests for user accounts: signup, login, logout, password reset, profile, addresses, wishlist."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Brand, Category, Product
from core.validators import validate_indian_pincode

from .admin import block_users, unblock_users
from .models import Address, WishlistItem

User = get_user_model()


class AccountAuthFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.password = "StrongUserPass!2026"
        self.user = User.objects.create_user(
            username="ananya",
            email="ananya@example.com",
            password=self.password,
            first_name="Ananya",
            last_name="Rao",
            phone="9876543210",
        )

    def test_signup_creates_user_and_logs_in(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "first_name": "Rohan Sharma",
                "email": "Rohan@Example.com",
                "phone": "+919812345678",
                "password1": "SafePassword!99",
                "password2": "SafePassword!99",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Your account has been created")
        created = User.objects.get(email="rohan@example.com")
        self.assertEqual(created.first_name, "Rohan")
        self.assertEqual(created.last_name, "Sharma")

    def test_signup_rejects_duplicate_email_and_bad_phone(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "first_name": "Copy User",
                "email": "ANANYA@example.com",
                "phone": "12345",
                "password1": "SafePassword!99",
                "password2": "Different!99",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "already registered")
        self.assertContains(resp, "10-digit Indian mobile number")

    def test_email_login_logout_and_lockout(self):
        # Case-insensitive email login works.
        resp = self.client.post(
            reverse("accounts:login"),
            {"email": "ANANYA@EXAMPLE.COM", "password": self.password},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "My Account")

        # Logout via POST.
        out = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertContains(out, "You have been logged out")
        self.assertContains(out, "Log In")

        # 5 wrong attempts lock login with 429 on 6th try.
        for _ in range(5):
            self.client.post(
                reverse("accounts:login"),
                {"email": "ananya@example.com", "password": "wrongpassword"},
            )
        locked = self.client.post(
            reverse("accounts:login"),
            {"email": "ananya@example.com", "password": self.password},
        )
        self.assertEqual(locked.status_code, 429)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_does_not_leak_email_existence(self):
        existing_resp = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "ananya@example.com"},
            follow=True,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertContains(existing_resp, "If that email is linked to an account")

        missing_resp = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "nobody@example.com"},
            follow=True,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertContains(missing_resp, "If that email is linked to an account")

    def test_admin_block_and_unblock_actions(self):
        staff = User.objects.create_superuser("boss", "boss@example.com", "StrongAdmin!99")

        class DummyAdmin:
            def message_user(self, request, message):
                self.msg = message

        class DummyReq:
            user = staff

        block_users(DummyAdmin(), DummyReq(), User.objects.filter(pk=self.user.pk))
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

        resp = self.client.post(
            reverse("accounts:login"),
            {"email": self.user.email, "password": self.password},
        )
        self.assertContains(resp, "blocked")

        unblock_users(DummyAdmin(), DummyReq(), User.objects.filter(pk=self.user.pk))
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)


class ProfileAddressWishlistTests(TestCase):
    def setUp(self):
        self.password = "StrongUserPass!2026"
        self.user1 = User.objects.create_user(
            username="user1", email="user1@example.com", password=self.password, first_name="One"
        )
        self.user2 = User.objects.create_user(
            username="user2", email="user2@example.com", password=self.password, first_name="Two"
        )
        self.cat = Category.objects.create(name="Bags", slug="bags", is_active=True)
        self.brand = Brand.objects.create(name="Demo Brand", slug="demo-brand", is_active=True)
        self.product = Product.objects.create(
            name="Demo Tote",
            category=self.cat,
            brand=self.brand,
            description="Sample tote.",
            price=Decimal("15000.00"),
            condition=Product.Condition.EXCELLENT,
            status=Product.Status.AVAILABLE,
        )

    def test_private_pages_require_login(self):
        for route in ["accounts:index", "accounts:profile", "accounts:addresses", "accounts:wishlist"]:
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 302)

    def test_pincode_validator(self):
        validate_indian_pincode("400001")
        for bad in ["012345", "12345", "1234567", "40000a"]:
            with self.assertRaises(ValidationError):
                validate_indian_pincode(bad)

    def test_profile_edit_and_password_change(self):
        self.client.force_login(self.user1)
        resp = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Updated",
                "last_name": "Name",
                "email": "user1@example.com",
                "phone": "9876543210",
            },
            follow=True,
        )
        self.assertContains(resp, "Your profile has been saved")
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.first_name, "Updated")

        pw_resp = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": self.password,
                "new_password1": "NewStrongPass!2027",
                "new_password2": "NewStrongPass!2027",
            },
            follow=True,
        )
        self.assertContains(pw_resp, "Your password has been updated")

    def test_address_crud_default_and_cross_user_blocked(self):
        self.client.force_login(self.user1)
        self.client.post(
            reverse("accounts:address_add"),
            {
                "label": "Home",
                "full_name": "User One",
                "phone": "9876543210",
                "street": "12 Park Road",
                "city": "Mumbai",
                "state": "Maharashtra",
                "pincode": "400001",
                "is_default": True,
            },
        )
        addr1 = Address.objects.get(user=self.user1)
        self.assertTrue(addr1.is_default)

        # User 2 must NOT be able to edit, delete, or set default on User 1's address.
        self.client.force_login(self.user2)
        self.assertEqual(self.client.get(reverse("accounts:address_edit", args=[addr1.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("accounts:address_delete", args=[addr1.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("accounts:address_default", args=[addr1.pk])).status_code, 404)

    def test_wishlist_add_live_status_update_and_remove(self):
        self.client.force_login(self.user1)
        self.client.post(reverse("accounts:wishlist_add", args=[self.product.pk]))
        self.assertEqual(WishlistItem.objects.filter(user=self.user1, product=self.product).count(), 1)

        # Change product status to Reserved and confirm wishlist partial reflects it.
        self.product.status = Product.Status.RESERVED
        self.product.save()
        partial = self.client.get(reverse("accounts:wishlist_partial"))
        self.assertContains(partial, "Reserved")

        # Remove item.
        self.client.post(reverse("accounts:wishlist_remove", args=[self.product.pk]))
        self.assertEqual(WishlistItem.objects.filter(user=self.user1).count(), 0)
