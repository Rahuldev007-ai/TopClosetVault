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


from django.utils import timezone
from .models import ContactMessageStatusHistory
from .realtime import broadcast_user_message_update


class ContactMessageStatusHistoryInline(admin.TabularInline):
    model = ContactMessageStatusHistory
    extra = 0
    readonly_fields = ("old_status", "new_status", "changed_by", "note", "changed_at")
    can_delete = False


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("reference_number", "subject", "name", "email", "phone", "status", "is_read", "created_at")
    list_filter = ("status", "is_read", "created_at")
    search_fields = ("reference_number", "subject", "name", "email", "phone", "message")
    readonly_fields = ("reference_number", "user", "name", "email", "phone", "subject", "message", "replied_at", "created_at")
    fields = (
        "reference_number",
        "user",
        "name",
        "email",
        "phone",
        "subject",
        "message",
        "status",
        "admin_reply",
        "replied_at",
        "is_read",
        "created_at",
    )
    inlines = [ContactMessageStatusHistoryInline]
    actions = [mark_messages_read, mark_messages_unread]

    def save_model(self, request, obj, form, change):
        old_status = ""
        if change:
            prev = ContactMessage.objects.filter(pk=obj.pk).first()
            old_status = prev.status if prev else ""
        if "admin_reply" in form.changed_data and obj.admin_reply.strip():
            obj.replied_at = timezone.now()
            if obj.status == ContactMessage.Status.NEW:
                obj.status = ContactMessage.Status.REPLIED
            obj.is_read = True
        super().save_model(request, obj, form, change)
        if change and old_status != obj.status:
            ContactMessageStatusHistory.objects.create(
                contact_message=obj,
                old_status=old_status,
                new_status=obj.status,
                changed_by=request.user,
                note="Updated from admin.",
            )
        if obj.user_id:
            broadcast_user_message_update(
                user_id=obj.user_id,
                reference_number=obj.reference_number,
                status=obj.status,
                has_reply=bool(obj.admin_reply.strip()),
            )

    def has_add_permission(self, request):
        return False


from .models import ChatConversation, ChatMessage  # noqa: E402
from .realtime import broadcast_chat_message  # noqa: E402


class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 1
    fields = ("text", "is_staff_reply", "is_read", "created_at")
    readonly_fields = ("created_at",)


@admin.register(ChatConversation)
class ChatConversationAdmin(admin.ModelAdmin):
    list_display = ("subject", "user", "status", "unread_for_staff_count", "updated_at")
    list_filter = ("status", "updated_at")
    search_fields = ("subject", "user__email", "messages__text")
    inlines = [ChatMessageInline]

    @admin.display(description="Unread")
    def unread_for_staff_count(self, obj):
        return obj.unread_for_staff

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for obj in instances:
            if isinstance(obj, ChatMessage) and not obj.pk:
                obj.sender = request.user
                obj.is_staff_reply = True
                obj.save()
                broadcast_chat_message(
                    obj.conversation_id,
                    {
                        "event": "chat_message",
                        "id": obj.pk,
                        "sender": "Staff",
                        "is_staff_reply": True,
                        "text": obj.text,
                        "created_at": obj.created_at.strftime("%d %b, %I:%M %p"),
                    },
                )
            else:
                obj.save()
        formset.save_m2m()
