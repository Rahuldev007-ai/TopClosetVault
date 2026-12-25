"""Tests for My Messages, guest ref numbers, email-check API, AJAX login, and /ws/my-messages/."""
from asgiref.sync import async_to_sync, sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from core.models import ContactMessage
from core.realtime import broadcast_user_message_update
from core.routing import websocket_urlpatterns

User = get_user_model()


class MyMessagesAndAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="msgu1", email="msgu1@example.com", password="StrongUserPass!2026"
        )
        self.other = User.objects.create_user(
            username="msgu2", email="msgu2@example.com", password="StrongUserPass!2026"
        )

    def test_guest_message_gets_ref_and_is_not_linked_by_email(self):
        resp = self.client.post(
            reverse("core:contact"),
            {
                "name": "Guest",
                "email": "msgu1@example.com",  # Same email as self.user, but NOT logged in!
                "subject": "Guest question",
                "message": "Hello from a guest visitor.",
                "website": "",
            },
            follow=True,
        )
        msg = ContactMessage.objects.get(subject="Guest question")
        self.assertIsNone(msg.user)
        self.assertTrue(msg.reference_number.startswith("MSG-"))
        self.assertContains(resp, msg.reference_number)

    def test_logged_in_message_is_linked_and_private(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("core:contact"),
            {
                "name": "User One",
                "email": "msgu1@example.com",
                "subject": "Member question",
                "message": "Hello from a logged-in member.",
                "website": "",
            },
        )
        msg = ContactMessage.objects.get(subject="Member question")
        self.assertEqual(msg.user, self.user)

        # Owner can view.
        self.assertEqual(self.client.get(reverse("core:message_detail", args=[msg.reference_number])).status_code, 200)

        # Another user cannot view.
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("core:message_detail", args=[msg.reference_number])).status_code, 404)

    def test_check_email_api_and_generic_ajax_login_error(self):
        used = self.client.get(reverse("accounts:check_email"), {"email": "msgu1@example.com"})
        self.assertFalse(used.json()["available"])

        free = self.client.get(reverse("accounts:check_email"), {"email": "new@example.com"})
        self.assertTrue(free.json()["available"])

        bad_login = self.client.post(
            reverse("accounts:login"),
            {"email": "msgu1@example.com", "password": "wrongpassword"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(bad_login.status_code, 400)
        self.assertEqual(bad_login.json()["message"], "Email or password is incorrect.")

    def test_private_messages_websocket_isolation(self):
        async def run_ws():
            app = URLRouter(websocket_urlpatterns)
            anon = WebsocketCommunicator(app, "/ws/my-messages/")
            ok_a, code_a = await anon.connect()
            self.assertFalse(ok_a)
            self.assertEqual(code_a, 4401)

            comm = WebsocketCommunicator(app, "/ws/my-messages/")
            comm.scope["user"] = self.user
            ok_u, _ = await comm.connect()
            self.assertTrue(ok_u)

            await sync_to_async(broadcast_user_message_update)(self.other.id, "MSG-OTHER", "replied", True)
            await sync_to_async(broadcast_user_message_update)(self.user.id, "MSG-MINE", "replied", True)

            data = await comm.receive_json_from()
            self.assertEqual(data["reference_number"], "MSG-MINE")
            await comm.disconnect()

        async_to_sync(run_ws)()
