from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import Address, User, WishlistItem


@admin.action(description="Block selected users (cannot log in)")
def block_users(modeladmin, request, queryset):
    # Prevent staff from accidentally blocking themselves.
    updated = queryset.exclude(pk=request.user.pk).update(is_active=False)
    modeladmin.message_user(request, f"Blocked {updated} user(s).")


@admin.action(description="Unblock selected users (allow log in)")
def unblock_users(modeladmin, request, queryset):
    updated = queryset.update(is_active=True)
    modeladmin.message_user(request, f"Unblocked {updated} user(s).")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for the custom User model."""

    list_display = (
        "email",
        "username",
        "first_name",
        "last_name",
        "phone",
        "is_active",
        "is_staff",
        "date_joined",
    )
    list_filter = ("is_active", "is_staff", "is_superuser", "groups", "date_joined")
    search_fields = ("email", "username", "first_name", "last_name", "phone")
    ordering = ("-date_joined",)
    actions = [block_users, unblock_users]

    fieldsets = BaseUserAdmin.fieldsets + (
        (_("Contact details"), {"fields": ("phone",)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (
            _("Required & contact details"),
            {
                "classes": ("wide",),
                "fields": ("email", "phone"),
            },
        ),
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("user", "label", "full_name", "city", "state", "pincode", "is_default")
    list_filter = ("is_default", "state", "city")
    search_fields = ("user__email", "user__first_name", "full_name", "phone", "city", "pincode")
    ordering = ("-updated_at",)


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "product_status", "added_at")
    list_filter = ("product__status", "added_at")
    search_fields = ("user__email", "product__name", "product__brand__name")
    ordering = ("-added_at",)

    @admin.display(description="Product status")
    def product_status(self, obj):
        return obj.product.get_status_display()
