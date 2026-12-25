"""Admin setup for categories, brands, products, and product photos."""
from django.contrib import admin
from django.utils.html import format_html

from core.realtime import broadcast_public_update

from .models import Brand, Category, Product, ProductImage


def _thumb(image_field, size: int = 48):
    if image_field:
        return format_html(
            '<img src="{}" style="width:{}px;height:{}px;object-fit:cover;border-radius:3px;border:1px solid #ddd;" alt="" />',
            image_field.url,
            size,
            size,
        )
    return "—"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "photo_preview", "sort_order", "show_in_menu", "is_active")
    list_editable = ("sort_order", "show_in_menu", "is_active")
    list_filter = ("is_active", "show_in_menu")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("photo_preview",)

    @admin.display(description="Photo")
    def photo_preview(self, obj):
        return _thumb(obj.image)


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "updated_at")
    list_editable = ("is_active",)
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("photo_preview", "image", "alt_text", "is_primary", "sort_order")
    readonly_fields = ("photo_preview",)

    @admin.display(description="Preview")
    def photo_preview(self, obj):
        return _thumb(obj.image, size=56)


@admin.action(description="Publish selected products (set to Available)")
def mark_available(modeladmin, request, queryset):
    updated = queryset.update(status=Product.Status.AVAILABLE)
    broadcast_public_update("product", action="bulk_status_changed")
    modeladmin.message_user(request, f"{updated} product(s) are now Available on the website.")


@admin.action(description="Mark selected products as Reserved")
def mark_reserved(modeladmin, request, queryset):
    updated = queryset.update(status=Product.Status.RESERVED)
    broadcast_public_update("product", action="bulk_status_changed")
    modeladmin.message_user(request, f"{updated} product(s) marked as Reserved.")


@admin.action(description="Mark selected products as Sold")
def mark_sold(modeladmin, request, queryset):
    updated = queryset.update(status=Product.Status.SOLD)
    broadcast_public_update("product", action="bulk_status_changed")
    modeladmin.message_user(request, f"{updated} product(s) marked as Sold.")


@admin.action(description="Move selected products to Draft (hide from visitors)")
def mark_draft(modeladmin, request, queryset):
    updated = queryset.update(status=Product.Status.DRAFT)
    broadcast_public_update("product", action="bulk_status_changed")
    modeladmin.message_user(request, f"{updated} product(s) moved to Draft and hidden from visitors.")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "photo_preview",
        "name",
        "category",
        "brand",
        "formatted_price",
        "condition",
        "status",
        "is_featured",
        "updated_at",
    )
    list_display_links = ("photo_preview", "name")
    list_editable = ("status", "is_featured")
    list_filter = ("status", "condition", "category", "brand", "is_featured")
    search_fields = ("name", "brand__name", "category__name", "description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProductImageInline]
    actions = [mark_available, mark_reserved, mark_sold, mark_draft]

    @admin.display(description="Photo")
    def photo_preview(self, obj):
        primary = obj.primary_image
        return _thumb(primary.image if primary else None)

    @admin.display(description="Price", ordering="price")
    def formatted_price(self, obj):
        return f"₹{obj.price:,.0f}"


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("photo_preview", "product", "is_primary", "sort_order", "uploaded_at")
    list_filter = ("is_primary", "product__category")
    search_fields = ("product__name", "alt_text")
    readonly_fields = ("photo_preview",)

    @admin.display(description="Preview")
    def photo_preview(self, obj):
        return _thumb(obj.image, size=56)
