"""WebSocket consumers for live site updates, staff notifications, and private user order updates."""
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .realtime import ADMIN_GROUP, PUBLIC_GROUP, user_consignments_group, user_orders_group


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
