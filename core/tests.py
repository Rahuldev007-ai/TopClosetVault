"""Week 1 test suite for TopClosetVault."""
import io

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from core.validators import (
    MAX_IMAGE_SIZE_BYTES,
    validate_image_upload,
    validate_indian_phone_number,
)


def _make_image_file(name: str, fmt: str = "JPEG", size=(32, 32)) -> SimpleUploadedFile:
    buffer = io.BytesIO()
    color = (210, 195, 165)
    mode = "RGB" if fmt == "JPEG" else "RGBA"
    image = Image.new(mode, size, color)
    image.save(buffer, format=fmt)
    content_type = {
        "JPEG": "image/jpeg",
        "PNG": "image/png",
        "WEBP": "image/webp",
        "GIF": "image/gif",
    }.get(fmt, "application/octet-stream")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)


class ProjectSetupTests(TestCase):
    EXPECTED_APPS = [
        "core",
        "accounts",
        "catalog",
        "cart",
        "orders",
        "consignments",
        "authenticity",
        "valuation",
        "shipping",
    ]

    def test_all_apps_registered(self):
        for app_label in self.EXPECTED_APPS:
            self.assertTrue(apps.is_installed(app_label), f"App '{app_label}' is not installed.")

    def test_settings_configuration(self):
        self.assertEqual(settings.TIME_ZONE, "Asia/Kolkata")
        self.assertEqual(settings.AUTH_USER_MODEL, "accounts.User")

    def test_home_page_status_and_template(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateUsed(response, "partials/navbar.html")
        self.assertTemplateUsed(response, "partials/footer.html")
        self.assertContains(response, "TopClosetVault")

    def test_url_reversing_and_coming_soon_pages(self):
        namespaced_routes = [
            "core:home",
            "accounts:index",
            "catalog:index",
            "cart:index",
            "orders:index",
            "consignments:index",
            "authenticity:index",
            "valuation:index",
            "shipping:index",
        ]
        for route in namespaced_routes:
            url = reverse(route)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Route '{route}' did not return 200.")

        category_url = reverse("core:coming_soon", kwargs={"feature": "handbags"})
        response = self.client.get(category_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/coming_soon.html")

    def test_admin_login_page(self):
        response = self.client.get(reverse("admin:login"))
        self.assertEqual(response.status_code, 200)

    def test_static_files_discovered(self):
        for asset in (
            "css/styles.css",
            "js/main.js",
            "images/hero-luxury.jpg",
            "images/category-handbags.jpg",
            "images/category-watches.jpg",
            "images/category-apparel.jpg",
            "images/category-footwear.jpg",
        ):
            found = finders.find(asset)
            self.assertIsNotNone(found, f"Static asset '{asset}' could not be discovered.")

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_custom_404_template(self):
        response = self.client.get("/this-route-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")


class CustomUserModelTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

    def test_email_is_normalized_and_unique_case_insensitive(self):
        user = self.User.objects.create_user(
            username="member1",
            email="Client@Example.COM",
            password="StrongTestPassword!9",
            phone="+919876543210",
        )
        self.assertEqual(user.email, "client@example.com")

        # Duplicate with different case should fail validation and DB constraint.
        duplicate = self.User(
            username="member2",
            email="CLIENT@example.com",
            password="StrongTestPassword!9",
        )
        with self.assertRaises(ValidationError):
            duplicate.clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.User.objects.create_user(
                    username="member2",
                    email="CLIENT@example.com",
                    password="StrongTestPassword!9",
                )

    def test_phone_is_optional(self):
        user = self.User(
            username="nophone",
            email="nophone@example.com",
            password="StrongTestPassword!9",
            phone="",
        )
        user.full_clean()

    def test_invalid_phone_rejected_on_user(self):
        user = self.User(
            username="badphone",
            email="badphone@example.com",
            password="StrongTestPassword!9",
            phone="12345",
        )
        with self.assertRaises(ValidationError):
            user.full_clean()


class ValidatorTests(TestCase):
    def test_image_validator_accepts_valid_formats(self):
        for filename, fmt in [
            ("bag.jpg", "JPEG"),
            ("watch.jpeg", "JPEG"),
            ("coat.png", "PNG"),
            ("shoe.webp", "WEBP"),
        ]:
            upload = _make_image_file(filename, fmt=fmt)
            validate_image_upload(upload)
            # Ensure pointer is reset after validation so file remains readable.
            self.assertEqual(upload.tell(), 0)

    def test_image_validator_rejects_unsupported_extension(self):
        upload = _make_image_file("anim.gif", fmt="GIF")
        with self.assertRaises(ValidationError) as ctx:
            validate_image_upload(upload)
        self.assertEqual(ctx.exception.code, "invalid_image_extension")

    def test_image_validator_rejects_fake_image_bytes(self):
        fake = SimpleUploadedFile("fake.jpg", b"not actually an image", content_type="image/jpeg")
        with self.assertRaises(ValidationError) as ctx:
            validate_image_upload(fake)
        self.assertEqual(ctx.exception.code, "corrupt_image")

    def test_image_validator_rejects_gif_disguised_as_jpg(self):
        disguised = _make_image_file("disguised.jpg", fmt="GIF")
        with self.assertRaises(ValidationError) as ctx:
            validate_image_upload(disguised)
        self.assertEqual(ctx.exception.code, "invalid_image_format")

    def test_image_validator_rejects_oversized_file(self):
        oversized = _make_image_file("huge.jpg", fmt="JPEG")
        oversized.size = MAX_IMAGE_SIZE_BYTES + 1
        with self.assertRaises(ValidationError) as ctx:
            validate_image_upload(oversized)
        self.assertEqual(ctx.exception.code, "image_too_large")

    def test_indian_phone_validator_accepts_valid_numbers(self):
        for valid in ["9876543210", "6123456789", "+919876543210", "+91 9876543210", "+91-8123456789", ""]:
            validate_indian_phone_number(valid)

    def test_indian_phone_validator_rejects_invalid_numbers(self):
        for invalid in [
            "5876543210",
            "987654321",
            "98765432100",
            "+19876543210",
            "98765abcde",
            "+91 1234567890",
        ]:
            with self.assertRaises(ValidationError) as ctx:
                validate_indian_phone_number(invalid)
            self.assertEqual(ctx.exception.code, "invalid_indian_phone")
