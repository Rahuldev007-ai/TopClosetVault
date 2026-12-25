"""Catalog models: categories, brands, products, and product photos."""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.validators import validate_image_upload


def validate_positive_price(value: Decimal) -> None:
    """Ensure product price is strictly greater than zero."""
    if value is None or value <= 0:
        raise ValidationError(
            "Price must be more than 0.",
            code="invalid_price",
        )


class Category(models.Model):
    """Product group such as Handbags, Watches, Clothes, or Shoes."""

    name = models.CharField(
        "Category name",
        max_length=100,
        unique=True,
        help_text="Example: Handbags",
    )
    slug = models.SlugField(
        "Web address name",
        max_length=110,
        unique=True,
        blank=True,
        help_text="Auto-filled from the name. Used in links.",
    )
    description = models.CharField(
        "Short description",
        max_length=180,
        blank=True,
        help_text="Shown under the category name on the home page.",
    )
    image = models.ImageField(
        "Category photo",
        upload_to="products/categories/",
        blank=True,
        null=True,
        validators=[validate_image_upload],
        help_text="Optional. JPG, PNG, or WEBP, max 5 MB.",
    )
    sort_order = models.PositiveIntegerField(
        "Order",
        default=0,
        help_text="Lower numbers appear first.",
    )
    show_in_menu = models.BooleanField(
        "Show in top menu",
        default=True,
        help_text="If checked, this category appears in the footer links.",
    )
    is_active = models.BooleanField(
        "Show on site",
        default=True,
        help_text="Uncheck to hide this category from visitors.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "name")
        verbose_name = "Category"
        verbose_name_plural = "Categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class Brand(models.Model):
    """Fashion brand or designer label."""

    name = models.CharField(
        "Brand name",
        max_length=100,
        unique=True,
        help_text="Example: Classic Leather House",
    )
    slug = models.SlugField(
        "Web address name",
        max_length=110,
        unique=True,
        blank=True,
        help_text="Auto-filled from the name. Used in filters.",
    )
    description = models.TextField(
        "Short description",
        blank=True,
        help_text="Optional note about the brand.",
    )
    is_active = models.BooleanField(
        "Show on site",
        default=True,
        help_text="Uncheck to hide this brand from filter lists.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "Brand"
        verbose_name_plural = "Brands"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class ProductQuerySet(models.QuerySet):
    """Custom queryset helpers to keep Draft products private."""

    def public(self):
        return self.exclude(status=Product.Status.DRAFT).filter(category__is_active=True)


class Product(models.Model):
    """Single item listed in the TopClosetVault catalog."""

    class Condition(models.TextChoices):
        LIKE_NEW = "like_new", "Like New"
        EXCELLENT = "excellent", "Excellent"
        VERY_GOOD = "very_good", "Very Good"
        GOOD = "good", "Good"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        AVAILABLE = "available", "Available"
        RESERVED = "reserved", "Reserved"
        SOLD = "sold", "Sold"

    name = models.CharField(
        "Product name",
        max_length=160,
        help_text="Keep it short and clear.",
    )
    slug = models.SlugField(
        "Web address name",
        max_length=180,
        unique=True,
        blank=True,
        help_text="Auto-filled from the product name. Must be unique.",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        help_text="Pick the group this item belongs to.",
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name="products",
        help_text="Pick the brand or maker.",
    )
    description = models.TextField(
        "Description",
        help_text="Describe size, material, color, and any signs of wear.",
    )
    price = models.DecimalField(
        "Price (INR)",
        max_digits=12,
        decimal_places=2,
        validators=[validate_positive_price],
        help_text="Enter an amount in rupees. Must be more than 0.",
    )
    condition = models.CharField(
        "Condition",
        max_length=20,
        choices=Condition.choices,
        default=Condition.EXCELLENT,
        help_text="Tell buyers how gently the item was used.",
    )
    status = models.CharField(
        "Status",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        help_text="Draft items are hidden from visitors.",
    )
    is_featured = models.BooleanField(
        "Feature on home page",
        default=False,
        db_index=True,
        help_text="Checked items appear on the home page (Draft items stay hidden).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Product"
        verbose_name_plural = "Products"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "product"
            candidate = base_slug
            counter = 2
            while Product.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{counter}"
                counter += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    @property
    def is_public(self) -> bool:
        return self.status != self.Status.DRAFT

    @property
    def primary_image(self):
        """Return the main photo, or the first uploaded photo if none is marked main."""
        images = list(self.images.all())
        for img in images:
            if img.is_primary:
                return img
        return images[0] if images else None

    def get_absolute_url(self) -> str:
        return reverse("catalog:detail", kwargs={"slug": self.slug})

    def __str__(self) -> str:
        return self.name


class ProductImage(models.Model):
    """Photo attached to a product. One product can have many photos."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(
        "Photo",
        upload_to="products/items/",
        validators=[validate_image_upload],
        help_text="JPG, PNG, or WEBP, max 5 MB.",
    )
    alt_text = models.CharField(
        "Photo description",
        max_length=160,
        blank=True,
        help_text="Short text describing the photo for screen readers.",
    )
    is_primary = models.BooleanField(
        "Main photo",
        default=False,
        help_text="Check to use this photo on product cards.",
    )
    sort_order = models.PositiveIntegerField(
        "Order",
        default=0,
        help_text="Lower numbers appear first in the gallery.",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-is_primary", "sort_order", "id")
        verbose_name = "Product photo"
        verbose_name_plural = "Product photos"

    def __str__(self) -> str:
        return f"Photo for {self.product.name}"
