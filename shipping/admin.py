from django.contrib import admin, messages

from .models import (
    ConsignmentShipment,
    OrderShipment,
    OrderShipmentHistory,
    ServiceablePincode,
    ShippingSettings,
)
from .services import ShippingError, mark_consignment_received, update_order_shipment_status


@admin.register(ShippingSettings)
class ShippingSettingsAdmin(admin.ModelAdmin):
    list_display = ("flat_charge", "free_shipping_above", "updated_at")

    def has_add_permission(self, request):
        return not ShippingSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ServiceablePincode)
class ServiceablePincodeAdmin(admin.ModelAdmin):
    list_display = ("pincode", "city", "state", "is_active")
    list_editable = ("is_active",)
    list_filter = ("is_active", "state")
    search_fields = ("pincode", "city", "state")


class OrderShipmentHistoryInline(admin.TabularInline):
    model = OrderShipmentHistory
    extra = 0
    readonly_fields = ("old_status", "new_status", "changed_by", "note", "changed_at")
    can_delete = False


def _bulk_ship_action(modeladmin, request, queryset, new_status):
    for shipment in queryset:
        try:
            update_order_shipment_status(shipment, new_status, actor=request.user, note="Updated in admin.")
        except ShippingError as exc:
            modeladmin.message_user(request, f"{shipment.order.order_number}: {exc}", level=messages.ERROR)


@admin.action(description="Mark selected shipments as Packed")
def act_packed(modeladmin, request, queryset):
    _bulk_ship_action(modeladmin, request, queryset, OrderShipment.Status.PACKED)


@admin.action(description="Mark selected shipments as Shipped")
def act_shipped(modeladmin, request, queryset):
    _bulk_ship_action(modeladmin, request, queryset, OrderShipment.Status.SHIPPED)


@admin.action(description="Mark selected shipments as Out for Delivery")
def act_out_for_delivery(modeladmin, request, queryset):
    _bulk_ship_action(modeladmin, request, queryset, OrderShipment.Status.OUT_FOR_DELIVERY)


@admin.action(description="Mark selected shipments as Delivered")
def act_delivered(modeladmin, request, queryset):
    _bulk_ship_action(modeladmin, request, queryset, OrderShipment.Status.DELIVERED)


@admin.register(OrderShipment)
class OrderShipmentAdmin(admin.ModelAdmin):
    list_display = ("order", "status", "courier_name", "tracking_number", "expected_delivery_date", "updated_at")
    list_filter = ("status", "courier_name", "expected_delivery_date")
    search_fields = ("order__order_number", "courier_name", "tracking_number")
    inlines = [OrderShipmentHistoryInline]
    actions = [act_packed, act_shipped, act_out_for_delivery, act_delivered]

    def save_model(self, request, obj, form, change):
        if change and "status" in form.changed_data:
            new_status = obj.status
            obj.status = OrderShipment.objects.get(pk=obj.pk).status
            super().save_model(request, obj, form, change)
            try:
                update_order_shipment_status(obj, new_status, actor=request.user, note="Updated from admin.")
            except ShippingError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
            return
        super().save_model(request, obj, form, change)


@admin.action(description="Mark selected seller items as Received")
def act_mark_received(modeladmin, request, queryset):
    for s in queryset:
        mark_consignment_received(s)
    modeladmin.message_user(request, "Marked selected shipments as Received.", level=messages.SUCCESS)


@admin.register(ConsignmentShipment)
class ConsignmentShipmentAdmin(admin.ModelAdmin):
    list_display = ("item", "direction", "status", "courier_name", "tracking_number", "updated_at")
    list_filter = ("direction", "status")
    search_fields = ("item__title", "courier_name", "tracking_number")
    actions = [act_mark_received]
