"""Consignment models: seller submissions, photos, status history, and seller earnings."""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse

from catalog.models import Brand, Category, Product, validate_positive_price
from core.validators import validate_image_upload


def validate_bill_file(value) -> None:
    """Allow PDF or real JPG/PNG/WEBP purchase bills up to 5 MB."""
    if value is None:
        return
    name = (getattr(value, "name", "") or "").lower()
    size = getattr(value, "size", 0) or 0
    if size > 5 * 1024 * 1024:
        from django.core.exceptions import ValidationError

        raise ValidationError("Purchase bill must be 5 MB or smaller.")
    if name.endswith(".pdf"):
        return
    validate_image_upload(value)


class ConsignmentItem(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under Review"
        AUTHENTICITY_CHECK = "authenticity_check", "Authenticity Check"
        PRICE_OFFERED = "price_offered", "Price Offered"
        ACCEPTED = "accepted", "Accepted"
        LISTED = "listed", "Listed"
        SOLD = "sold", "Sold"
        NEEDS_DETAILS = "needs_details", "Needs More Details"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    ALLOWED_TRANSITIONS = {
        Status.DRAFT: {Status.SUBMITTED, Status.WITHDRAWN},
        Status.SUBMITTED: {Status.UNDER_REVIEW, Status.NEEDS_DETAILS, Status.REJECTED, Status.WITHDRAWN},
        Status.UNDER_REVIEW: {Status.AUTHENTICITY_CHECK, Status.NEEDS_DETAILS, Status.REJECTED, Status.WITHDRAWN},
        Status.NEEDS_DETAILS: {Status.SUBMITTED, Status.UNDER_REVIEW, Status.REJECTED, Status.WITHDRAWN},
        Status.AUTHENTICITY_CHECK: {Status.PRICE_OFFERED, Status.NEEDS_DETAILS, Status.REJECTED, Status.WITHDRAWN},
        Status.PRICE_OFFERED: {Status.ACCEPTED, Status.REJECTED, Status.WITHDRAWN},
        Status.ACCEPTED: {Status.LISTED, Status.WITHDRAWN},
        Status.LISTED: {Status.SOLD},
        Status.SOLD: set(),
        Status.REJECTED: set(),
        Status.WITHDRAWN: set(),
    }

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consignments",
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="consignments")
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="consignments")
    title = models.CharField("Item name", max_length=160)
    description = models.TextField("Description")
    condition = models.CharField(
        "Condition",
        max_length=20,
        choices=Product.Condition.choices,
        default=Product.Condition.EXCELLENT,
    )
    expected_price = models.DecimalField(
        "Expected price (INR)",
        max_digits=12,
        decimal_places=2,
        validators=[validate_positive_price],
    )
    purchase_bill = models.FileField(
        "Purchase bill (private)",
        upload_to="uploads/bills/",
        blank=True,
        null=True,
        validators=[validate_bill_file],
        help_text="Optional. PDF, JPG, PNG, or WEBP, max 5 MB. Only you and staff can view it.",
    )
    status = models.CharField(
        "Status",
        max_length=25,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    staff_note = models.TextField("Note from team", blank=True)
    linked_product = models.OneToOneField(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consignment_source",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "Consignment item"
        verbose_name_plural = "Consignment items"

    def can_transition_to(self, new_status: str) -> bool:
        return new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    @property
    def can_edit(self) -> bool:
        return self.status in {self.Status.DRAFT, self.Status.NEEDS_DETAILS}

    @property
    def can_withdraw(self) -> bool:
        return self.status in {
            self.Status.DRAFT,
            self.Status.SUBMITTED,
            self.Status.UNDER_REVIEW,
            self.Status.NEEDS_DETAILS,
            self.Status.AUTHENTICITY_CHECK,
            self.Status.PRICE_OFFERED,
            self.Status.ACCEPTED,
        }

    @property
    def primary_photo(self):
        return self.photos.first()

    def get_absolute_url(self) -> str:
        return reverse("consignments:detail", kwargs={"pk": self.pk})

    def __str__(self) -> str:
        return f"{self.title} ({self.get_status_display()})"


class ConsignmentPhoto(models.Model):
    item = models.ForeignKey(ConsignmentItem, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("Photo", upload_to="uploads/consignments/", validators=[validate_image_upload])
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("id",)
        verbose_name = "Consignment photo"
        verbose_name_plural = "Consignment photos"

    def __str__(self) -> str:
        return f"Photo for {self.item.title}"


class ConsignmentStatusHistory(models.Model):
    item = models.ForeignKey(ConsignmentItem, on_delete=models.CASCADE, related_name="history")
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
        verbose_name = "Status history"
        verbose_name_plural = "Status history"

    def __str__(self) -> str:
        return f"{self.item.title}: {self.old_status} → {self.new_status}"


class SellerEarning(models.Model):
    class PayoutStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"

    item = models.OneToOneField(ConsignmentItem, on_delete=models.CASCADE, related_name="earning")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="seller_earnings",
    )
    order_number = models.CharField(max_length=32, blank=True)
    sale_price = models.DecimalField(max_digits=12, decimal_places=2)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("15.00"))
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2)
    seller_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=PayoutStatus.choices, default=PayoutStatus.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Seller earning"
        verbose_name_plural = "Seller earnings"

    def __str__(self) -> str:
        return f"{self.item.title} — ₹{self.seller_amount:,.0f} ({self.get_status_display()})"
