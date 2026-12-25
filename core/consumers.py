"""WebSocket consumers for live site updates and staff notifications."""
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .realtime import ADMIN_GROUP, PUBLIC_GROUP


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
    """Staff-only WebSocket stream for new contact messages and unread counts."""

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
