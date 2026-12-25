"""Admin setup for website content and contact messages."""
from django.contrib import admin
from django.utils.html import format_html

from .models import (
    FAQ,
    ContactMessage,
    HomeBanner,
    HowItWorksStep,
    SiteSettings,
    TrustPoint,
)


def _thumb(image_field, size: int = 48):
    if image_field:
        return format_html(
            '<img src="{}" style="width:{}px;height:{}px;object-fit:cover;border-radius:3px;border:1px solid #ddd;" alt="" />',
            image_field.url,
            size,
            size,
        )
    return "—"


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ("site_name", "logo_preview", "contact_email", "contact_phone", "updated_at")
    readonly_fields = ("logo_preview", "updated_at")
    fieldsets = (
        ("Brand", {"fields": ("site_name", "tagline", "logo", "logo_preview")}),
        ("Contact details", {"fields": ("contact_email", "contact_phone", "contact_address")}),
        ("Social links", {"fields": ("instagram_url", "facebook_url", "x_url")}),
        ("Footer", {"fields": ("footer_note", "updated_at")}),
    )

    @admin.display(description="Current logo")
    def logo_preview(self, obj):
        return _thumb(obj.logo, size=56)

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(HomeBanner)
class HomeBannerAdmin(admin.ModelAdmin):
    list_display = ("title", "photo_preview", "sort_order", "is_active", "updated_at")
    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title", "label", "subtitle")
    readonly_fields = ("photo_preview",)

    @admin.display(description="Photo")
    def photo_preview(self, obj):
        return _thumb(obj.image)


@admin.register(HowItWorksStep)
class HowItWorksStepAdmin(admin.ModelAdmin):
    list_display = ("step_number", "title", "is_active")
    list_editable = ("is_active",)
    list_filter = ("is_active",)
    search_fields = ("title", "description")


@admin.register(TrustPoint)
class TrustPointAdmin(admin.ModelAdmin):
    list_display = ("title", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title", "description")


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("question", "answer")


@admin.action(description="Mark selected messages as read")
def mark_messages_read(modeladmin, request, queryset):
    updated = queryset.update(is_read=True)
    modeladmin.message_user(request, f"Marked {updated} message(s) as read.")


@admin.action(description="Mark selected messages as unread")
def mark_messages_unread(modeladmin, request, queryset):
    updated = queryset.update(is_read=False)
    modeladmin.message_user(request, f"Marked {updated} message(s) as unread.")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "phone", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("subject", "name", "email", "phone", "message")
    readonly_fields = ("name", "email", "phone", "subject", "message", "created_at")
    actions = [mark_messages_read, mark_messages_unread]

    def has_add_permission(self, request):
        return False
