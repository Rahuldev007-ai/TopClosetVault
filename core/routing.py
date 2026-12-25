"""WebSocket URL routes for Django Channels."""
from django.urls import path

from .consumers import (
    AdminNotificationsConsumer,
    SiteUpdatesConsumer,
    UserConsignmentsConsumer,
    UserOrdersConsumer,
)

websocket_urlpatterns = [
    path("ws/updates/", SiteUpdatesConsumer.as_asgi()),
    path("ws/admin-notifications/", AdminNotificationsConsumer.as_asgi()),
    path("ws/my-orders/", UserOrdersConsumer.as_asgi()),
    path("ws/my-consignments/", UserConsignmentsConsumer.as_asgi()),
]
