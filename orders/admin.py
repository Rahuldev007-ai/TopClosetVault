from django.contrib import admin, messages

from .models import Order, OrderItem
from .services import OrderError, change_order_status


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "brand_name", "category_name", "condition_label", "price")
    can_delete = False


def _bulk_transition(modeladmin, request, queryset, new_status: str):
    changed = 0
    skipped = 0
    for order in queryset:
        try:
            change_order_status(order, new_status, by_user=False)
            changed += 1
        except OrderError:
            skipped += 1
    if changed:
        modeladmin.message_user(
            request,
            f"Updated {changed} order(s) to {dict(Order.Status.choices)[new_status]}.",
            level=messages.SUCCESS,
        )
    if skipped:
        modeladmin.message_user(
            request,
            f"Skipped {skipped} order(s) because that status change is not allowed.",
            level=messages.WARNING,
        )


@admin.action(description="Mark selected orders as Confirmed")
def action_confirm(modeladmin, request, queryset):
    _bulk_transition(modeladmin, request, queryset, Order.Status.CONFIRMED)


@admin.action(description="Mark selected orders as Shipped")
def action_ship(modeladmin, request, queryset):
    _bulk_transition(modeladmin, request, queryset, Order.Status.SHIPPED)


@admin.action(description="Mark selected orders as Delivered (sets items Sold)")
def action_deliver(modeladmin, request, queryset):
    _bulk_transition(modeladmin, request, queryset, Order.Status.DELIVERED)


@admin.action(description="Cancel selected orders (sets items Available)")
def action_cancel(modeladmin, request, queryset):
    _bulk_transition(modeladmin, request, queryset, Order.Status.CANCELLED)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "user",
        "status",
        "formatted_total",
        "shipping_city",
        "shipping_pincode",
        "created_at",
    )
    list_filter = ("status", "created_at", "shipping_state")
    search_fields = (
        "order_number",
        "user__email",
        "shipping_full_name",
        "shipping_phone",
        "shipping_city",
        "shipping_pincode",
        "items__product_name",
    )
    readonly_fields = (
        "order_number",
        "user",
        "payment_method",
        "total_amount",
        "idempotency_key",
        "shipping_label",
        "shipping_full_name",
        "shipping_phone",
        "shipping_street",
        "shipping_city",
        "shipping_state",
        "shipping_pincode",
        "created_at",
        "updated_at",
    )
    inlines = [OrderItemInline]
    actions = [action_confirm, action_ship, action_deliver, action_cancel]

    @admin.display(description="Total", ordering="total_amount")
    def formatted_total(self, obj):
        return f"₹{obj.total_amount:,.0f}"

    def save_model(self, request, obj, form, change):
        if change and "status" in form.changed_data:
            new_status = obj.status
            original = Order.objects.get(pk=obj.pk)
            try:
                change_order_status(original, new_status, by_user=False)
                self.message_user(
                    request,
                    f"Order {original.order_number} updated to {dict(Order.Status.choices)[new_status]}.",
                )
            except OrderError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
            return
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product_name", "brand_name", "price")
    search_fields = ("order__order_number", "product_name", "brand_name")
