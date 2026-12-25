"""Signals for live catalog updates. Never broadcast Draft product details."""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from core.realtime import broadcast_public_update

from .models import Brand, Category, Product, ProductImage


@receiver([post_save, post_delete], sender=Category)
def on_category_change(sender, instance, **kwargs):
    broadcast_public_update("catalog", action="changed")


@receiver([post_save, post_delete], sender=Brand)
def on_brand_change(sender, instance, **kwargs):
    broadcast_public_update("catalog", action="changed")


@receiver(post_save, sender=Product)
def on_product_saved(sender, instance, **kwargs):
    # Broadcast a generic refresh signal so Draft products moving to Available appear,
    # and Available products moved back to Draft disappear immediately — without sending
    # any Draft data over the WebSocket payload.
    slug = instance.slug if instance.is_public else ""
    broadcast_public_update("product", action="changed", slug=slug)


@receiver(post_delete, sender=Product)
def on_product_deleted(sender, instance, **kwargs):
    broadcast_public_update("product", action="deleted")


@receiver([post_save, post_delete], sender=ProductImage)
def on_product_image_change(sender, instance, **kwargs):
    product = instance.product
    slug = product.slug if product.is_public else ""
    broadcast_public_update("product", action="changed", slug=slug)
