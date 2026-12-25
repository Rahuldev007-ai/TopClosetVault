"""Reusable validators for TopClosetVault."""
import os
import re
from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_SIZE_MB = 5
MAX_IMAGE_SIZE_BYTES = MAX_IMAGE_SIZE_MB * 1024 * 1024

INDIAN_PHONE_REGEX = re.compile(r"^(?:\+91[\s-]?)?[6-9]\d{9}$")
INDIAN_PINCODE_REGEX = re.compile(r"^[1-9]\d{5}$")


def validate_image_upload(value) -> None:
    """Validate that an uploaded file is a real JPG, PNG, or WEBP image up to 5 MB."""
    if value is None:
        return

    filename = getattr(value, "name", "") or ""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            _("Unsupported image format. Please upload a JPG, PNG, or WEBP image."),
            code="invalid_image_extension",
        )

    size = getattr(value, "size", None)
    if size is not None and size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError(
            _(f"Image file is too large. Maximum allowed size is {MAX_IMAGE_SIZE_MB} MB."),
            code="image_too_large",
        )

    # Read and verify actual image bytes with Pillow.
    current_pos = value.tell() if hasattr(value, "tell") and hasattr(value, "seek") else None
    try:
        if hasattr(value, "seek"):
            value.seek(0)
        with Image.open(value) as img:
            detected_format = (img.format or "").upper()
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise ValidationError(
            _("The uploaded file does not appear to be a valid image. Please upload a real JPG, PNG, or WEBP file."),
            code="corrupt_image",
        )
    finally:
        if current_pos is not None and hasattr(value, "seek"):
            try:
                value.seek(current_pos)
            except (OSError, ValueError):
                pass

    if detected_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError(
            _("Unsupported image content. Only real JPG, PNG, and WEBP images are accepted."),
            code="invalid_image_format",
        )


def validate_indian_phone_number(value: str) -> None:
    """Validate a 10-digit Indian mobile number with optional +91 prefix."""
    if not value:
        return

    cleaned = value.strip()
    if not INDIAN_PHONE_REGEX.match(cleaned):
        raise ValidationError(
            _("Enter a valid 10-digit Indian mobile number (starting with 6–9), optionally prefixed with +91."),
            code="invalid_indian_phone",
        )


def validate_indian_pincode(value: str) -> None:
    """Validate a 6-digit Indian PIN code."""
    if not value:
        return
    cleaned = value.strip()
    if not INDIAN_PINCODE_REGEX.match(cleaned):
        raise ValidationError(
            _("Enter a valid 6-digit Indian PIN code (for example, 400001)."),
            code="invalid_indian_pincode",
        )
