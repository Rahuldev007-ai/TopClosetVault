"""WebSocket consumers for live site updates, staff notifications, and private user order updates."""
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .realtime import (
    ADMIN_GROUP,
    PUBLIC_GROUP,
    chat_group,
    user_consignments_group,
    user_messages_group,
    user_orders_group,
)


class SiteUpdatesConsumer(AsyncJsonWebsocketConsumer):
    """Public WebSocket stream sending safe refresh signals to visitors."""

    async def connect(self):
        await self.channel_layer.group_add(PUBLIC_GROUP, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(PUBLIC_GROUP, self.channel_name)

    async def site_update(self, event):
        await self.send_json(event["payload"])


class AdminNotificationsConsumer(AsyncJsonWebsocketConsumer):
    """Staff-only WebSocket stream for new contact messages and new orders."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated or not user.is_staff:
            await self.close(code=4403)
            return
        await self.channel_layer.group_add(ADMIN_GROUP, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(ADMIN_GROUP, self.channel_name)

    async def admin_notification(self, event):
        await self.send_json(event["payload"])


class UserOrdersConsumer(AsyncJsonWebsocketConsumer):
    """Private WebSocket stream so each user only receives updates for their own orders."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.group_name = user_orders_group(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def order_update(self, event):
        await self.send_json(event["payload"])


class UserConsignmentsConsumer(AsyncJsonWebsocketConsumer):
    """Private WebSocket stream so sellers only receive updates for their own items."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.group_name = user_consignments_group(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def consignment_update(self, event):
        await self.send_json(event["payload"])


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """Private real-time chat room for one user + staff."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.conversation_id = int(self.scope["url_route"]["kwargs"]["conversation_id"])
        allowed = await self._can_access(user, self.conversation_id)
        if not allowed:
            await self.close(code=4403)
            return

        self.group_name = chat_group(self.conversation_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        user = self.scope.get("user")
        text = (content.get("message") or "").strip()
        if not text or len(text) > 2000:
            return
        saved = await self._save_message(user, self.conversation_id, text)
        if not saved:
            return
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "chat.message", "payload": saved},
        )

    async def chat_message(self, event):
        await self.send_json(event["payload"])

    @database_sync_to_async
    def _can_access(self, user, conversation_id: int) -> bool:
        from .models import ChatConversation

        conv = ChatConversation.objects.filter(pk=conversation_id).first()
        if not conv:
            return False
        return user.is_staff or conv.user_id == user.id

    @database_sync_to_async
    def _save_message(self, user, conversation_id: int, text: str):
        from .models import ChatConversation, ChatMessage

        conv = ChatConversation.objects.filter(pk=conversation_id).first()
        if not conv or conv.status == ChatConversation.Status.CLOSED:
            return None
        msg = ChatMessage.objects.create(
            conversation=conv,
            sender=user,
            text=text,
            is_staff_reply=user.is_staff,
            is_read=False,
        )
        conv.save(update_fields=["updated_at"])
        return {
            "event": "chat_message",
            "id": msg.pk,
            "sender": "Staff" if msg.is_staff_reply else (user.display_name or "You"),
            "is_staff_reply": msg.is_staff_reply,
            "text": msg.text,
            "created_at": msg.created_at.strftime("%d %b, %I:%M %p"),
        }


class UserMessagesConsumer(AsyncJsonWebsocketConsumer):
    """Private WebSocket stream so users only receive updates for their own contact messages."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.group_name = user_messages_group(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def message_update(self, event):
        await self.send_json(event["payload"])
