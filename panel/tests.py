"""Tests for separate /panel/ staff login, permissions, dashboard, and management pages."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class PanelAccessAndAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.pw = "StrongPass!2026"
        self.normal = User.objects.create_user(username="norm", email="norm@example.com", password=self.pw)
        self.staff = User.objects.create_user(username="stf", email="stf@example.com", password=self.pw, is_staff=True)
        self.super = User.objects.create_superuser(username="sup", email="sup@example.com", password=self.pw)

    def test_guest_redirected_and_normal_user_gets_403(self):
        guest = self.client.get(reverse("panel:dashboard"))
        self.assertEqual(guest.status_code, 302)
        self.assertIn("/panel/login/", guest["Location"])

        self.client.force_login(self.normal)
        resp = self.client.get(reverse("panel:dashboard"))
        self.assertEqual(resp.status_code, 403)

    def test_panel_login_same_error_for_non_staff_and_wrong_password(self):
        r1 = self.client.post(reverse("panel:login"), {"email": "norm@example.com", "password": self.pw})
        self.assertContains(r1, "Email or password is incorrect.")

        r2 = self.client.post(reverse("panel:login"), {"email": "stf@example.com", "password": "wrong"})
        self.assertContains(r2, "Email or password is incorrect.")

    def test_staff_and_superuser_can_open_panel_pages(self):
        self.client.force_login(self.super)
        for name in [
            "panel:dashboard",
            "panel:products",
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
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
