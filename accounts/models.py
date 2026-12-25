from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from core.validators import validate_indian_phone_number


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

    def __str__(self) -> str:
        return self.email or self.username
