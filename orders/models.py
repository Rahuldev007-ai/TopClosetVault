"""Order, Payment, and WebhookEvent models with immutable snapshots and strict rules."""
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

    class PaymentMethod(models.TextChoices):
        COD = "cod", "Cash on Delivery"
        ONLINE = "online", "Pay Online (Razorpay Test Mode)"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid (COD)"
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUND_NEEDED = "refund_needed", "Needs Refund"
        REFUNDED = "refunded", "Refunded"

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
        db_index=True,
    )
    payment_method = models.CharField(
        "Payment method",
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.COD,
    )
    payment_status = models.CharField(
        "Payment status",
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
        db_index=True,
    )
    shipping_charge = models.DecimalField("Shipping charge (INR)", max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField("Total (INR)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    reservation_expires_at = models.DateTimeField(
        "Reservation expires at",
        null=True,
        blank=True,
        help_text="Unpaid online orders hold items for 15 minutes.",
    )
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
    def amount_paise(self) -> int:
        return int((self.total_amount * Decimal("100")).quantize(Decimal("1")))

    @property
    def can_cancel(self) -> bool:
        return self.status in {self.Status.PLACED, self.Status.CONFIRMED}

    @property
    def can_retry_payment(self) -> bool:
        return (
            self.payment_method == self.PaymentMethod.ONLINE
            and self.payment_status in {self.PaymentStatus.PENDING, self.PaymentStatus.FAILED}
            and self.status != self.Status.CANCELLED
        )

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


class Payment(models.Model):
    """Read-only record of every Razorpay payment attempt for an order."""

    class Status(models.TextChoices):
        CREATED = "created", "Created"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUND_NEEDED = "refund_needed", "Needs Refund"
        REFUNDED = "refunded", "Refunded"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    razorpay_order_id = models.CharField("Razorpay Order ID", max_length=100, unique=True)
    razorpay_payment_id = models.CharField("Razorpay Payment ID", max_length=100, blank=True, db_index=True)
    razorpay_signature = models.CharField("Razorpay Signature", max_length=255, blank=True)
    amount_paise = models.PositiveIntegerField("Amount (paise)")
    currency = models.CharField(max_length=8, default="INR")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED)
    failure_reason = models.CharField(max_length=255, blank=True)
    refund_id = models.CharField("Refund ID", max_length=100, blank=True)
    refunded_at = models.DateTimeField("Refunded at", null=True, blank=True)
    created_at = models.DateTimeField("Created on", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Payment"
        verbose_name_plural = "Payments"

    def __str__(self) -> str:
        return f"{self.order.order_number} — {self.razorpay_order_id} ({self.get_status_display()})"


class WebhookEvent(models.Model):
    """Stores processed Razorpay webhook event IDs so repeats are safely ignored."""

    event_id = models.CharField(max_length=120, unique=True)
    event_type = models.CharField(max_length=80)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-processed_at",)
        verbose_name = "Webhook event"
        verbose_name_plural = "Webhook events"

    def __str__(self) -> str:
        return f"{self.event_type} ({self.event_id})"
