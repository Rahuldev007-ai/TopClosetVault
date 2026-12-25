from django.contrib import admin, messages
from django.utils.html import format_html

from authenticity.models import AuthenticityCheck
from valuation.models import ValuationOffer

from .models import (
    ConsignmentItem,
    ConsignmentPhoto,
    ConsignmentStatusHistory,
    SellerEarning,
)
from .services import (
    ConsignmentError,
    create_catalog_product_from_consignment,
    mark_earning_paid,
    transition_item_status,
)


def _thumb(image_field, size: int = 52):
    if image_field:
        return format_html(
            '<img src="{}" style="width:{}px;height:{}px;object-fit:cover;border-radius:3px;border:1px solid #ddd;" alt="" />',
            image_field.url,
            size,
            size,
        )
    return "—"


class ConsignmentPhotoInline(admin.TabularInline):
    model = ConsignmentPhoto
    extra = 0
    readonly_fields = ("photo_preview", "uploaded_at")

    @admin.display(description="Preview")
    def photo_preview(self, obj):
        return _thumb(obj.image)


class AuthenticityCheckInline(admin.StackedInline):
    model = AuthenticityCheck
    extra = 0


class ValuationOfferInline(admin.StackedInline):
    model = ValuationOffer
    extra = 0
    readonly_fields = ("preview_payout",)

    @admin.display(description="Seller gets")
    def preview_payout(self, obj):
        if obj.pk and obj.suggested_price:
            return f"₹{obj.seller_payout:,.2f} (store keeps ₹{obj.commission_amount:,.2f})"
        return "Save to calculate"


class ConsignmentStatusHistoryInline(admin.TabularInline):
    model = ConsignmentStatusHistory
    extra = 0
    readonly_fields = ("old_status", "new_status", "changed_by", "note", "changed_at")
    can_delete = False


@admin.action(description="Move selected items to Under Review")
def action_under_review(modeladmin, request, queryset):
    for item in queryset:
        try:
            transition_item_status(item, ConsignmentItem.Status.UNDER_REVIEW, actor=request.user, note="Moved to Under Review.")
        except ConsignmentError as exc:
            modeladmin.message_user(request, f"{item.title}: {exc}", level=messages.ERROR)


@admin.action(description="Move selected items to Authenticity Check")
def action_auth_check(modeladmin, request, queryset):
    for item in queryset:
        try:
            transition_item_status(item, ConsignmentItem.Status.AUTHENTICITY_CHECK, actor=request.user, note="Started manual authenticity check.")
        except ConsignmentError as exc:
            modeladmin.message_user(request, f"{item.title}: {exc}", level=messages.ERROR)


@admin.action(description="Send Price Offer to seller")
def action_send_offer(modeladmin, request, queryset):
    for item in queryset:
        try:
            transition_item_status(item, ConsignmentItem.Status.PRICE_OFFERED, actor=request.user, note="Price offer sent to seller.")
        except ConsignmentError as exc:
            modeladmin.message_user(request, f"{item.title}: {exc}", level=messages.ERROR)


@admin.action(description="Create catalog product from Accepted item")
def action_list_product(modeladmin, request, queryset):
    for item in queryset:
        try:
            product = create_catalog_product_from_consignment(item, actor=request.user)
            modeladmin.message_user(request, f"Listed '{product.name}' in the shop.", level=messages.SUCCESS)
        except ConsignmentError as exc:
            modeladmin.message_user(request, f"{item.title}: {exc}", level=messages.ERROR)


@admin.register(ConsignmentItem)
class ConsignmentItemAdmin(admin.ModelAdmin):
    list_display = ("photo_preview", "title", "seller", "category", "brand", "status", "expected_price", "bill_link", "updated_at")
    list_display_links = ("photo_preview", "title")
    list_filter = ("status", "category", "brand", "condition", "created_at")
    search_fields = ("title", "seller__email", "brand__name", "category__name")
    readonly_fields = ("linked_product", "created_at", "updated_at")
    inlines = [ConsignmentPhotoInline, AuthenticityCheckInline, ValuationOfferInline, ConsignmentStatusHistoryInline]
    actions = [action_under_review, action_auth_check, action_send_offer, action_list_product]

    @admin.display(description="Photo")
    def photo_preview(self, obj):
        p = obj.primary_photo
        return _thumb(p.image if p else None)

    @admin.display(description="Bill")
    def bill_link(self, obj):
        if obj.purchase_bill:
            return format_html('<a href="/consignments/{}/bill/" target="_blank">Open Bill</a>', obj.pk)
        return "—"


@admin.action(description="Mark selected earnings as Paid (manual only)")
def action_mark_paid(modeladmin, request, queryset):
    for earning in queryset:
        mark_earning_paid(earning)
    modeladmin.message_user(request, "Marked selected earnings as Paid.", level=messages.SUCCESS)


@admin.register(SellerEarning)
class SellerEarningAdmin(admin.ModelAdmin):
    list_display = ("item", "seller", "order_number", "sale_price", "commission_amount", "seller_amount", "status", "paid_at")
    list_filter = ("status", "created_at")
    search_fields = ("item__title", "seller__email", "order_number")
    readonly_fields = ("item", "seller", "order_number", "sale_price", "commission_percent", "commission_amount", "seller_amount", "paid_at", "created_at")
    actions = [action_mark_paid]

    def has_add_permission(self, request):
        return False
