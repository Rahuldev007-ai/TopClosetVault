from django.contrib import admin, messages

from .models import Order, OrderItem, Payment, WebhookEvent
from .razorpay_service import PaymentError, refund_paid_payment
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


@admin.action(description="Refund paid payment via Razorpay Test API (once only)")
def action_refund_payment(modeladmin, request, queryset):
    for payment in queryset:
        try:
            refund_paid_payment(payment)
            modeladmin.message_user(
                request,
                f"Refunded payment {payment.razorpay_payment_id} for order {payment.order.order_number}.",
                level=messages.SUCCESS,
            )
        except PaymentError as exc:
            modeladmin.message_user(request, str(exc), level=messages.ERROR)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "user",
        "status",
        "payment_method",
        "payment_status",
        "formatted_total",
        "created_at",
    )
    list_filter = ("status", "payment_method", "payment_status", "created_at")
    search_fields = (
        "order_number",
        "user__email",
        "shipping_full_name",
        "shipping_city",
        "payments__razorpay_order_id",
        "payments__razorpay_payment_id",
    )
    readonly_fields = (
        "order_number",
        "user",
        "payment_method",
        "payment_status",
        "reservation_expires_at",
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
            original = Order.objects.get(pk=obj.pk)
            try:
                change_order_status(original, obj.status, by_user=False)
                self.message_user(
                    request,
                    f"Order {original.order_number} updated to {dict(Order.Status.choices)[obj.status]}.",
                )
            except OrderError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
            return
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "razorpay_order_id",
        "razorpay_payment_id",
        "status",
        "amount_rupees",
        "refund_id",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("order__order_number", "razorpay_order_id", "razorpay_payment_id", "refund_id")
    readonly_fields = [f.name for f in Payment._meta.fields]
    actions = [action_refund_payment]

    @admin.display(description="Amount")
    def amount_rupees(self, obj):
        return f"₹{obj.amount_paise / 100:,.2f}"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ("event_id", "event_type", "processed_at")
    list_filter = ("event_type", "processed_at")
    search_fields = ("event_id", "event_type")
    readonly_fields = ("event_id", "event_type", "processed_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product_name", "brand_name", "price")
    search_fields = ("order__order_number", "product_name", "brand_name")
