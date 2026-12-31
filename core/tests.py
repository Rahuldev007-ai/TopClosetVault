"""Test suite for TopClosetVault: setup, dynamic content, catalog, forms, admin actions, and WebSockets."""
import io
from decimal import Decimal

from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from catalog.admin import mark_available, mark_reserved, mark_sold
from catalog.models import Brand, Category, Product
from core.models import (
    FAQ,
    ContactMessage,
    HomeBanner,
    HowItWorksStep,
    SiteSettings,
    TrustPoint,
)
from core.realtime import broadcast_admin_notification, broadcast_public_update
from core.routing import websocket_urlpatterns
from core.validators import (
    MAX_IMAGE_SIZE_BYTES,
    validate_image_upload,
    validate_indian_phone_number,
)


def _make_image_file(name: str, fmt: str = "JPEG", size=(32, 32)) -> SimpleUploadedFile:
    buffer = io.BytesIO()
    mode = "RGB" if fmt == "JPEG" else "RGBA"
    image = Image.new(mode, size, (210, 195, 165))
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
        self.assertEqual(settings.ASGI_APPLICATION, "config.asgi.application")

    def test_home_page_empty_state_and_templates(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateUsed(response, "partials/navbar.html")
        self.assertTemplateUsed(response, "partials/footer.html")
        self.assertContains(response, "No home banners are added yet")
        self.assertContains(response, "No featured products are listed yet")

    def test_url_reversing_and_pages(self):
        for route in [
            "core:home",
            "core:contact",
            "accounts:login",
            "accounts:signup",
            "accounts:password_reset",
            "catalog:index",
            "cart:index",
            "authenticity:index",
            "valuation:index",
            "shipping:index",
        ]:
            response = self.client.get(reverse(route))
            self.assertEqual(response.status_code, 200, f"Route '{route}' did not return 200.")

        # Private account, order, and consignment routes redirect anonymous visitors to Log In.
        for private_route in ["accounts:index", "orders:index", "consignments:index"]:
            resp = self.client.get(reverse(private_route))
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp["Location"])

    def test_admin_login_page(self):
        response = self.client.get(reverse("admin:login"))
        self.assertEqual(response.status_code, 200)

    def test_static_files_discovered(self):
        for asset in ("css/styles.css", "js/main.js", "js/live-updates.js", "images/hero-luxury.jpg"):
            self.assertIsNotNone(finders.find(asset), f"Static asset '{asset}' missing.")

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_custom_404_template(self):
        response = self.client.get("/this-route-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")


class DynamicCatalogTests(TestCase):
    def setUp(self):
        self.site = SiteSettings.load()
        self.site.site_name = "Test Vault"
        self.site.contact_email = "team@example.com"
        self.site.save()

        self.banner = HomeBanner.objects.create(
            title="Live Test Banner",
            subtitle="Editable from admin.",
            primary_button_text="Shop Now",
            primary_button_url="/catalog/",
            is_active=True,
        )
        self.step = HowItWorksStep.objects.create(step_number=1, title="Pick", description="Choose an item.")
        self.trust = TrustPoint.objects.create(title="Honest Notes", description="Clear wear details.")
        self.faq = FAQ.objects.create(question="Is this live?", answer="Yes, from the database.")

        self.category = Category.objects.create(name="Handbags", slug="handbags", is_active=True)
        self.brand = Brand.objects.create(name="Sample House", slug="sample-house", is_active=True)

        self.available = Product.objects.create(
            name="Available Bag",
            category=self.category,
            brand=self.brand,
            description="Clean leather bag.",
            price=Decimal("25000.00"),
            condition=Product.Condition.LIKE_NEW,
            status=Product.Status.AVAILABLE,
            is_featured=True,
        )
        self.draft = Product.objects.create(
            name="Secret Draft Bag",
            category=self.category,
            brand=self.brand,
            description="Must stay hidden.",
            price=Decimal("99000.00"),
            condition=Product.Condition.GOOD,
            status=Product.Status.DRAFT,
            is_featured=True,
        )

    def test_home_renders_database_content_and_hides_draft(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Test Vault")
        self.assertContains(response, "Live Test Banner")
        self.assertContains(response, "Available Bag")
        self.assertContains(response, "Is this live?")
        self.assertNotContains(response, "Secret Draft Bag")

    def test_catalog_search_filter_sort_and_hide_draft(self):
        response = self.client.get(reverse("catalog:index"), {"q": "Available", "sort": "price_low"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Available Bag")
        self.assertNotContains(response, "Secret Draft Bag")

        empty = self.client.get(reverse("catalog:index"), {"q": "nonexistentword"})
        self.assertContains(empty, "No products found")

    def test_draft_product_detail_returns_404(self):
        ok_resp = self.client.get(self.available.get_absolute_url())
        self.assertEqual(ok_resp.status_code, 200)

        hidden_resp = self.client.get(self.draft.get_absolute_url())
        self.assertEqual(hidden_resp.status_code, 404)

    def test_product_price_must_be_positive(self):
        bad = Product(
            name="Zero Price Bag",
            category=self.category,
            brand=self.brand,
            description="Invalid price.",
            price=Decimal("0.00"),
            condition=Product.Condition.GOOD,
            status=Product.Status.DRAFT,
        )
        with self.assertRaises(ValidationError):
            bad.full_clean()

    def test_admin_bulk_actions_and_dashboard_counts(self):
        User = get_user_model()
        staff = User.objects.create_superuser("admin", "admin@example.com", "StrongAdminPass!9")
        client = Client()
        client.force_login(staff)

        dashboard = client.get(reverse("admin:index"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.context["tcv_stats"]["available"], 1)
        self.assertEqual(dashboard.context["tcv_stats"]["draft"], 1)

        class DummyAdmin:
            def message_user(self, request, message):
                self.last_message = message

        dummy = DummyAdmin()
        qs = Product.objects.filter(pk=self.draft.pk)
        mark_available(dummy, None, qs)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Product.Status.AVAILABLE)

        mark_reserved(dummy, None, qs)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Product.Status.RESERVED)

        mark_sold(dummy, None, qs)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Product.Status.SOLD)

    def test_seed_sample_data_command_is_idempotent(self):
        call_command("seed_sample_data")
        first_count = Product.objects.count()
        call_command("seed_sample_data")
        self.assertEqual(Product.objects.count(), first_count)


class ContactFormTests(TestCase):
    def test_valid_contact_submission_saves_and_prevents_duplicates(self):
        payload = {
            "name": "Priya Nair",
            "email": "priya@example.com",
            "phone": "9876543210",
            "subject": "Question about bag",
            "message": "Is the caramel bag still available to view?",
            "website": "",
        }
        resp = self.client.post(reverse("core:contact"), payload, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Your message has been sent")
        self.assertEqual(ContactMessage.objects.count(), 1)

        # Duplicate submission immediately after should be blocked.
        dup_resp = self.client.post(reverse("core:contact"), payload, follow=True)
        self.assertContains(dup_resp, "You already sent this message")
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_honeypot_blocks_spam(self):
        resp = self.client.post(
            reverse("core:contact"),
            {
                "name": "Bot",
                "email": "bot@example.com",
                "subject": "Buy cheap",
                "message": "Spam message content here.",
                "website": "http://spam.example.com",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)


class LiveWebSocketTests(TestCase):
    def test_public_stream_receives_updates(self):
        async def run_test():
            application = URLRouter(websocket_urlpatterns)
            communicator = WebsocketCommunicator(application, "/ws/updates/")
            connected, _ = await communicator.connect()
            self.assertTrue(connected)

            from asgiref.sync import sync_to_async
            await sync_to_async(broadcast_public_update)("home", "changed")

            msg = await communicator.receive_json_from()
            self.assertEqual(msg["event"], "content_updated")
            self.assertEqual(msg["scope"], "home")
            await communicator.disconnect()

        async_to_sync(run_test)()

    def test_admin_stream_rejects_anonymous_and_allows_staff(self):
        User = get_user_model()
        staff = User.objects.create_superuser("wsadmin", "wsadmin@example.com", "StrongAdminPass!9")

        async def run_test():
            application = URLRouter(websocket_urlpatterns)

            # Anonymous visitor must be rejected.
            anon = WebsocketCommunicator(application, "/ws/admin-notifications/")
            anon_connected, close_code = await anon.connect()
            self.assertFalse(anon_connected)
            self.assertEqual(close_code, 4403)

            # Staff user is allowed and receives contact alerts.
            staff_comm = WebsocketCommunicator(application, "/ws/admin-notifications/")
            staff_comm.scope["user"] = staff
            connected, _ = await staff_comm.connect()
            self.assertTrue(connected)

            from asgiref.sync import sync_to_async
            await sync_to_async(broadcast_admin_notification)("Bag question", "Priya", 1)

            msg = await staff_comm.receive_json_from()
            self.assertEqual(msg["event"], "new_contact_message")
            self.assertEqual(msg["unread_count"], 1)
            await staff_comm.disconnect()

        async_to_sync(run_test)()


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

        duplicate = self.User(username="member2", email="CLIENT@example.com", password="StrongTestPassword!9")
        with self.assertRaises(ValidationError):
            duplicate.clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.User.objects.create_user(
                    username="member2", email="CLIENT@example.com", password="StrongTestPassword!9"
                )


class ValidatorTests(TestCase):
    def test_image_validator_valid_and_invalid(self):
        for filename, fmt in [("bag.jpg", "JPEG"), ("coat.png", "PNG"), ("shoe.webp", "WEBP")]:
            upload = _make_image_file(filename, fmt=fmt)
            validate_image_upload(upload)
            self.assertEqual(upload.tell(), 0)

        with self.assertRaises(ValidationError):
            validate_image_upload(_make_image_file("anim.gif", fmt="GIF"))

        fake = SimpleUploadedFile("fake.jpg", b"not an image", content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            validate_image_upload(fake)

        oversized = _make_image_file("huge.jpg", fmt="JPEG")
        oversized.size = MAX_IMAGE_SIZE_BYTES + 1
        with self.assertRaises(ValidationError):
            validate_image_upload(oversized)

    def test_indian_phone_validator_valid_and_invalid(self):
        for valid in ["9876543210", "+919876543210", "+91 9876543210", ""]:
            validate_indian_phone_number(valid)
        for invalid in ["5876543210", "987654321", "+19876543210", "abc"]:
            with self.assertRaises(ValidationError):
                validate_indian_phone_number(invalid)


class PublicStorefrontTests(TestCase):
    def test_all_public_storefront_pages_load_with_common_layout(self):
        pages = [
            ("core:home", "TopClosetVault"),
            ("core:about", "About"),
            ("core:contact", "Contact"),
            ("core:how_it_works", "How Consignment Works"),
            ("core:support", "Customer Support"),
            ("core:faq", "FAQ"),
            ("core:privacy", "Privacy Policy"),
            ("core:terms", "Terms"),
            ("core:returns", "Return Policy"),
        ]
        for url_name, expected_text in pages:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"{url_name} returned {resp.status_code}")
            self.assertContains(resp, expected_text)
            # Common layout: search entry point + key navigation links
            self.assertContains(resp, 'role="search"')
            self.assertContains(resp, reverse("catalog:index"))
            self.assertContains(resp, reverse("core:how_it_works"))
            self.assertContains(resp, reverse("core:support"))
            self.assertContains(resp, reverse("consignments:index"))
            self.assertContains(resp, reverse("accounts:signup"))

    def test_how_consignment_works_and_support_render_db_content(self):
        from core.models import FAQ, HowItWorksStep, TrustPoint

        HowItWorksStep.objects.create(
            step_number=1,
            title="Share Photos Online",
            description="Upload 3 to 8 clear photos of your luxury item.",
            is_active=True,
        )
        TrustPoint.objects.create(
            title="Manual Staff Checks",
            description="Every item is reviewed by our team before listing.",
            is_active=True,
        )
        FAQ.objects.create(
            question="Can I cancel my order?",
            answer="Yes, before it is shipped.",
            is_active=True,
        )

        resp_how = self.client.get(reverse("core:how_it_works"))
        self.assertContains(resp_how, "Share Photos Online")
        self.assertContains(resp_how, "Manual Staff Checks")

        resp_sup = self.client.get(reverse("core:support"))
        self.assertContains(resp_sup, "Can I cancel my order?")
        self.assertContains(resp_sup, "Yes, before it is shipped.")

    def test_storefront_static_images_exist(self):
        from django.contrib.staticfiles import finders

        for path in [
            "css/styles.css",
            "js/main.js",
            "images/hero-luxury.jpg",
            "images/category-handbags.jpg",
            "images/category-apparel.jpg",
            "images/category-footwear.jpg",
            "images/category-watches.jpg",
        ]:
            self.assertIsNotNone(finders.find(path), f"Missing static file: {path}")
