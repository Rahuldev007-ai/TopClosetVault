"""WebSocket URL routes for Django Channels."""
from django.urls import path

from .consumers import (
    AdminNotificationsConsumer,
    ChatConsumer,
    SiteUpdatesConsumer,
    UserConsignmentsConsumer,
    UserMessagesConsumer,
    UserOrdersConsumer,
)

websocket_urlpatterns = [
    path("ws/updates/", SiteUpdatesConsumer.as_asgi()),
    path("ws/admin-notifications/", AdminNotificationsConsumer.as_asgi()),
    path("ws/my-orders/", UserOrdersConsumer.as_asgi()),
    path("ws/my-consignments/", UserConsignmentsConsumer.as_asgi()),
    path("ws/my-messages/", UserMessagesConsumer.as_asgi()),
    path("ws/chat/<int:conversation_id>/", ChatConsumer.as_asgi()),
]
