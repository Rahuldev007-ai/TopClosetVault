"""Shipping models: settings, serviceable PIN codes, order shipments, and seller item shipments."""
from decimal import Decimal
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.validators import validate_indian_pincode


def validate_safe_tracking_url(value: str) -> None:
    """Accept only http:// or https:// tracking links."""
    if not value:
        return
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValidationError("Enter a safe tracking link starting with http:// or https://.")


class ShippingSettings(models.Model):
    """Admin-editable shipping charge and free-shipping threshold."""

    flat_charge = models.DecimalField(
        "Standard shipping charge (INR)",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Charge added to orders below the free shipping limit.",
    )
    free_shipping_above = models.DecimalField(
        "Free shipping above (INR)",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Orders at or above this subtotal get free shipping (0 means always free).",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Shipping settings"
        verbose_name_plural = "Shipping settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self) -> str:
        return f"Standard ₹{self.flat_charge:,.0f} (free above ₹{self.free_shipping_above:,.0f})"


class ServiceablePincode(models.Model):
    """List of Indian PIN codes the store delivers to."""

    pincode = models.CharField("PIN code", max_length=6, unique=True, validators=[validate_indian_pincode])
    city = models.CharField("City", max_length=100, blank=True)
    state = models.CharField("State", max_length=100, blank=True)
    is_active = models.BooleanField("Active", default=True)

    class Meta:
        ordering = ("pincode",)
        verbose_name = "Serviceable PIN code"
        verbose_name_plural = "Serviceable PIN codes"

    def __str__(self) -> str:
        return f"{self.pincode} ({self.city})" if self.city else self.pincode


class OrderShipment(models.Model):
    class Status(models.TextChoices):
        PREPARING = "preparing", "Preparing"
        PACKED = "packed", "Packed"
        SHIPPED = "shipped", "Shipped"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for Delivery"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        RETURNED = "returned", "Returned"

    ALLOWED_TRANSITIONS = {
        Status.PREPARING: {Status.PACKED, Status.SHIPPED, Status.RETURNED},
        Status.PACKED: {Status.SHIPPED, Status.RETURNED},
        Status.SHIPPED: {Status.OUT_FOR_DELIVERY, Status.DELIVERED, Status.FAILED, Status.RETURNED},
        Status.OUT_FOR_DELIVERY: {Status.DELIVERED, Status.FAILED, Status.RETURNED},
        Status.FAILED: {Status.OUT_FOR_DELIVERY, Status.RETURNED},
        Status.DELIVERED: set(),
        Status.RETURNED: set(),
    }

    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="shipment")
    courier_name = models.CharField("Courier name", max_length=100, blank=True)
    tracking_number = models.CharField("Tracking number", max_length=100, blank=True)
    tracking_url = models.URLField(
        "Tracking link",
        blank=True,
        validators=[validate_safe_tracking_url],
        help_text="Must start with http:// or https://.",
    )
    expected_delivery_date = models.DateField("Expected delivery date", null=True, blank=True)
    status = models.CharField("Shipping status", max_length=25, choices=Status.choices, default=Status.PREPARING)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "Order shipment"
        verbose_name_plural = "Order shipments"

    def can_transition_to(self, new_status: str) -> bool:
        return new_status == self.status or new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def __str__(self) -> str:
        return f"{self.order.order_number} — {self.get_status_display()}"


class OrderShipmentHistory(models.Model):
    shipment = models.ForeignKey(OrderShipment, on_delete=models.CASCADE, related_name="history")
    old_status = models.CharField(max_length=25, blank=True)
    new_status = models.CharField(max_length=25)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    note = models.TextField(blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-changed_at", "-id")
        verbose_name = "Shipment history"
        verbose_name_plural = "Shipment history"

    def __str__(self) -> str:
        return f"{self.shipment.order.order_number}: {self.old_status} → {self.new_status}"


class ConsignmentShipment(models.Model):
    """Inbound (seller → store) and return (store → seller) shipments for consignment items."""

    class Direction(models.TextChoices):
        INBOUND = "inbound", "Seller to Store"
        RETURN = "return", "Return to Seller"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Waiting for Dispatch"
        SENT = "sent", "In Transit"
        RECEIVED = "received", "Received"
        RETURNED = "returned", "Returned to Seller"

    item = models.ForeignKey(
        "consignments.ConsignmentItem",
        on_delete=models.CASCADE,
        related_name="shipments",
    )
    direction = models.CharField(max_length=15, choices=Direction.choices, default=Direction.INBOUND)
    courier_name = models.CharField("Courier name", max_length=100, blank=True)
    tracking_number = models.CharField("Tracking number", max_length=100, blank=True)
    tracking_url = models.URLField(
        "Tracking link",
        blank=True,
        validators=[validate_safe_tracking_url],
        help_text="Must start with http:// or https://.",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    notes = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "Seller item shipment"
        verbose_name_plural = "Seller item shipments"

    def __str__(self) -> str:
        return f"{self.item.title} ({self.get_direction_display()} — {self.get_status_display()})"
