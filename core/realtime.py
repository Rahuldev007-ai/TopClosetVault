"""Helpers to broadcast safe live updates over Django Channels."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

PUBLIC_GROUP = "site_updates"
ADMIN_GROUP = "admin_notifications"


def broadcast_public_update(scope: str, action: str = "changed", slug: str = "") -> None:
    """Notify open visitor pages that public content changed.

    Never send private data, contact messages, or Draft product details here.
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
