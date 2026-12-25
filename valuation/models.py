"""Manual staff valuation offers for consignment items."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from catalog.models import validate_positive_price


class ValuationOffer(models.Model):
    item = models.OneToOneField(
        "consignments.ConsignmentItem",
        on_delete=models.CASCADE,
        related_name="valuation_offer",
    )
    suggested_price = models.DecimalField(
        "Suggested selling price (INR)",
        max_digits=12,
        decimal_places=2,
        validators=[validate_positive_price],
    )
    commission_percent = models.DecimalField(
        "Store commission (%)",
        max_digits=5,
        decimal_places=2,
        default=Decimal("15.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("90.00"))],
    )
    offer_expires_at = models.DateField(
        "Offer valid until",
        null=True,
        blank=True,
    )
    notes = models.TextField("Notes for seller", blank=True)
    offered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    offered_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Valuation offer"
        verbose_name_plural = "Valuation offers"

    @property
    def commission_amount(self) -> Decimal:
        return ((self.suggested_price * self.commission_percent) / Decimal("100")).quantize(Decimal("0.01"))

    @property
    def seller_payout(self) -> Decimal:
        return (self.suggested_price - self.commission_amount).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.item.title} — ₹{self.suggested_price:,.0f}"
