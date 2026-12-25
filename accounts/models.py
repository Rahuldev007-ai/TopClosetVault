from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from core.validators import validate_indian_phone_number, validate_indian_pincode


class User(AbstractUser):
    """Custom user model with case-insensitive unique email and optional Indian phone."""

    email = models.EmailField(
        _("email address"),
        unique=True,
        blank=False,
        null=False,
        error_messages={
            "unique": _("An account with this email address already exists."),
        },
    )
    phone = models.CharField(
        _("phone number"),
        max_length=16,
        blank=True,
        validators=[validate_indian_phone_number],
        help_text=_("Optional 10-digit Indian mobile number, optionally prefixed with +91."),
    )

    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="accounts_user_email_ci_unique",
                violation_error_message=_("An account with this email address already exists."),
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email).strip().lower()
            existing = self.__class__.objects.filter(email__iexact=self.email)
            if self.pk:
                existing = existing.exclude(pk=self.pk)
            if existing.exists():
                raise ValidationError(
                    {"email": _("An account with this email address already exists.")}
                )
        if self.phone:
            self.phone = self.phone.strip()

    def save(self, *args, **kwargs) -> None:
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email).strip().lower()
        if self.phone:
            self.phone = self.phone.strip()
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        full = self.get_full_name().strip()
        return full or self.username or self.email

    def __str__(self) -> str:
        return self.email or self.username


class Address(models.Model):
    """Saved delivery address belonging to a single user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="addresses",
    )
    label = models.CharField(
        "Address name",
        max_length=50,
        default="Home",
        help_text="Short name like Home or Work.",
    )
    full_name = models.CharField("Full name", max_length=120)
    phone = models.CharField(
        "Mobile number",
        max_length=16,
        validators=[validate_indian_phone_number],
        help_text="10-digit Indian mobile number.",
    )
    street = models.CharField("House number and street", max_length=255)
    city = models.CharField("City", max_length=100)
    state = models.CharField("State", max_length=100)
    pincode = models.CharField(
        "PIN code",
        max_length=6,
        validators=[validate_indian_pincode],
        help_text="6-digit Indian PIN code.",
    )
    is_default = models.BooleanField("Default address", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-is_default", "-updated_at")
        verbose_name = "Address"
        verbose_name_plural = "Addresses"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            Address.objects.filter(user=self.user, is_default=True).exclude(pk=self.pk).update(
                is_default=False
            )

    def __str__(self) -> str:
        return f"{self.label} — {self.city} ({self.pincode})"


class WishlistItem(models.Model):
    """Product saved by a user for later."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wishlist_items",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="wishlisted_by",
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-added_at",)
        verbose_name = "Wishlist item"
        verbose_name_plural = "Wishlist items"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="accounts_wishlist_user_product_unique",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user.email} — {self.product.name}"
