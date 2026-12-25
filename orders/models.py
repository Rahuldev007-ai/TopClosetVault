"""Order models with immutable product/price/address snapshots and strict status rules."""
import secrets
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


def generate_order_number() -> str:
    return f"TCV-{secrets.token_hex(4).upper()}"


class Order(models.Model):
    class Status(models.TextChoices):
        PLACED = "placed", "Placed"
        CONFIRMED = "confirmed", "Confirmed"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    ALLOWED_TRANSITIONS = {
        Status.PLACED: {Status.CONFIRMED, Status.CANCELLED},
        Status.CONFIRMED: {Status.SHIPPED, Status.CANCELLED},
        Status.SHIPPED: {Status.DELIVERED},
        Status.DELIVERED: set(),
        Status.CANCELLED: set(),
    }

    order_number = models.CharField(max_length=32, unique=True, default=generate_order_number, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        "Order status",
        max_length=20,
        choices=Status.choices,
        default=Status.PLACED,
    )
    payment_method = models.CharField(
        "Payment method",
        max_length=20,
        default="cod",
        help_text="Cash on Delivery only for now.",
    )
    total_amount = models.DecimalField("Total (INR)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    # Prevents duplicate orders when a user double-clicks "Place Order".
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)

    # Address snapshot stored inside the order so later edits do not change old orders.
    shipping_label = models.CharField(max_length=50, default="Home")
    shipping_full_name = models.CharField(max_length=120)
    shipping_phone = models.CharField(max_length=16)
    shipping_street = models.CharField(max_length=255)
    shipping_city = models.CharField(max_length=100)
    shipping_state = models.CharField(max_length=100)
    shipping_pincode = models.CharField(max_length=6)

    created_at = models.DateTimeField("Placed on", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Order"
        verbose_name_plural = "Orders"

    @property
    def can_cancel(self) -> bool:
        return self.status in {self.Status.PLACED, self.Status.CONFIRMED}

    def can_transition_to(self, new_status: str) -> bool:
        if new_status == self.status:
            return True
        return new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def clean(self):
        if self.pk:
            original = Order.objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if original and original != self.status:
                if self.status not in self.ALLOWED_TRANSITIONS.get(original, set()):
                    raise ValidationError(
                        {"status": f"Cannot change order from {original.title()} to {self.status.title()}."}
                    )

    def get_absolute_url(self) -> str:
        return reverse("orders:detail", kwargs={"order_number": self.order_number})

    def __str__(self) -> str:
        return f"{self.order_number} ({self.get_status_display()})"


class OrderItem(models.Model):
    """Snapshot of a single purchased item inside an order."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )
    product_name = models.CharField(max_length=160)
    brand_name = models.CharField(max_length=100)
    category_name = models.CharField(max_length=100)
    condition_label = models.CharField(max_length=40)
    price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = "Order item"
        verbose_name_plural = "Order items"

    @property
    def quantity(self) -> int:
        return 1

    def __str__(self) -> str:
        return f"{self.product_name} — ₹{self.price:,.0f}"
