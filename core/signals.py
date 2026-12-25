"""Signals that broadcast live updates when content changes in admin."""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import (
    FAQ,
    ContactMessage,
    HomeBanner,
    HowItWorksStep,
    SiteSettings,
    TrustPoint,
)
from .realtime import broadcast_admin_notification, broadcast_public_update


@receiver(post_save, sender=SiteSettings)
def on_site_settings_change(sender, instance, **kwargs):
    broadcast_public_update("site", action="updated")


@receiver([post_save, post_delete], sender=HomeBanner)
def on_banner_change(sender, instance, **kwargs):
    broadcast_public_update("home", action="changed")


@receiver([post_save, post_delete], sender=HowItWorksStep)
def on_step_change(sender, instance, **kwargs):
    broadcast_public_update("home", action="changed")


@receiver([post_save, post_delete], sender=TrustPoint)
def on_trust_point_change(sender, instance, **kwargs):
    broadcast_public_update("home", action="changed")


@receiver([post_save, post_delete], sender=FAQ)
def on_faq_change(sender, instance, **kwargs):
    broadcast_public_update("home", action="changed")


@receiver(post_save, sender=ContactMessage)
def on_contact_message_created(sender, instance, created, **kwargs):
    if created:
        unread = ContactMessage.objects.filter(is_read=False).count()
        broadcast_admin_notification(
            message_subject=instance.subject,
            sender_name=instance.name,
            unread_count=unread,
        )
