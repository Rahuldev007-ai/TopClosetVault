"""Helpers to broadcast safe live updates over Django Channels."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

PUBLIC_GROUP = "site_updates"
ADMIN_GROUP = "admin_notifications"


def user_orders_group(user_id: int) -> str:
    return f"user_orders_{user_id}"


def broadcast_public_update(scope: str, action: str = "changed", slug: str = "") -> None:
    """Notify open visitor pages that public content changed.

    Never send private data, contact messages, orders, or Draft product details here.
    """
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        PUBLIC_GROUP,
        {
            "type": "site.update",
            "payload": {
                "event": "content_updated",
                "scope": scope,
                "action": action,
                "slug": slug,
            },
        },
    )


def broadcast_admin_notification(message_subject: str, sender_name: str, unread_count: int) -> None:
    """Notify signed-in staff when a new contact message arrives."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        ADMIN_GROUP,
        {
            "type": "admin.notification",
            "payload": {
                "event": "new_contact_message",
                "subject": message_subject,
                "sender": sender_name,
                "unread_count": unread_count,
            },
        },
    )


def broadcast_admin_order_notification(order_number: str, customer_name: str, total_amount: str) -> None:
    """Notify signed-in staff when a new order is placed."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        ADMIN_GROUP,
        {
            "type": "admin.notification",
            "payload": {
                "event": "new_order",
                "order_number": order_number,
                "customer": customer_name,
                "total": total_amount,
            },
        },
    )


def broadcast_user_order_update(user_id: int, order_number: str, status: str) -> None:
    """Notify only the owning user when one of their orders changes status."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        user_orders_group(user_id),
        {
            "type": "order.update",
            "payload": {
                "event": "order_updated",
                "order_number": order_number,
                "status": status,
            },
        },
    )


def user_consignments_group(user_id: int) -> str:
    return f"user_consignments_{user_id}"


def broadcast_admin_consignment_notification(item_id: int, title: str) -> None:
    """Notify staff when a seller submits a new consignment item."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        ADMIN_GROUP,
        {
            "type": "admin.notification",
            "payload": {
                "event": "new_consignment",
                "item_id": item_id,
                "title": title,
            },
        },
    )


def broadcast_user_consignment_update(user_id: int, item_id: int, status: str) -> None:
    """Notify only the owning seller when their item status changes."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        user_consignments_group(user_id),
        {
            "type": "consignment.update",
            "payload": {
                "event": "consignment_updated",
                "item_id": item_id,
                "status": status,
            },
        },
    )


def chat_group(conversation_id: int) -> str:
    return f"support_chat_{conversation_id}"


def broadcast_chat_message(conversation_id: int, payload: dict) -> None:
    """Deliver a chat message only to participants in that conversation room."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        chat_group(conversation_id),
        {
            "type": "chat.message",
            "payload": payload,
        },
    )


def broadcast_admin_dashboard_refresh() -> None:
    """Tell open admin dashboards to re-fetch live stats and charts."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        ADMIN_GROUP,
        {
            "type": "admin.notification",
            "payload": {"event": "dashboard_refresh"},
        },
    )


def user_messages_group(user_id: int) -> str:
    return f"user_messages_{user_id}"


def broadcast_user_message_update(user_id: int, reference_number: str, status: str, has_reply: bool = False) -> None:
    """Notify only the owning user when their contact message status or reply updates."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        user_messages_group(user_id),
        {
            "type": "message.update",
            "payload": {
                "event": "contact_message_updated",
                "reference_number": reference_number,
                "status": status,
                "has_reply": has_reply,
            },
        },
    )
