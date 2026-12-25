"""Shipping charge, PIN check, order shipment transitions, and seller shipment helpers."""
from decimal import Decimal

from django.db import transaction

from core.realtime import broadcast_user_consignment_update, broadcast_user_order_update
from orders.models import Order
from orders.services import OrderError, change_order_status

from .models import (
    ConsignmentShipment,
    OrderShipment,
    OrderShipmentHistory,
    ServiceablePincode,
    ShippingSettings,
)


class ShippingError(Exception):
    """Friendly shipping rule error."""


def is_pincode_serviceable(pincode: str) -> bool:
    """If admin added active PIN codes, require a match. Otherwise allow any valid PIN."""
    cleaned = (pincode or "").strip()
    if not cleaned:
        return False
    active_qs = ServiceablePincode.objects.filter(is_active=True)
    if not active_qs.exists():
        return True
    return active_qs.filter(pincode=cleaned).exists()


def calculate_shipping_charge(subtotal: Decimal) -> Decimal:
    """Compute shipping charge on the server from ShippingSettings."""
    cfg = ShippingSettings.load()
    if cfg.flat_charge <= 0:
        return Decimal("0.00")
    if cfg.free_shipping_above > 0 and subtotal >= cfg.free_shipping_above:
        return Decimal("0.00")
    return cfg.flat_charge


def update_order_shipment_status(
    shipment: OrderShipment,
    new_status: str,
    *,
    actor=None,
    note: str = "",
) -> OrderShipment:
    """Validate and apply a shipment status change, syncing the order and COD payment status."""
    with transaction.atomic():
        locked = OrderShipment.objects.select_for_update().select_related("order").get(pk=shipment.pk)
        order = locked.order
        old_status = locked.status

        if old_status == new_status:
            return locked

        if not locked.can_transition_to(new_status):
            raise ShippingError(
                f"Cannot change shipment from {locked.get_status_display()} to "
                f"{dict(OrderShipment.Status.choices).get(new_status, new_status)}."
            )

        # Only Paid online orders or Cash on Delivery orders can be shipped.
        if new_status in {OrderShipment.Status.SHIPPED, OrderShipment.Status.OUT_FOR_DELIVERY, OrderShipment.Status.DELIVERED}:
            if order.payment_method == Order.PaymentMethod.ONLINE and order.payment_status != Order.PaymentStatus.PAID:
                raise ShippingError("Only paid online orders or Cash on Delivery orders can be shipped.")

        locked.status = new_status
        locked.save(update_fields=["status", "updated_at"])

        OrderShipmentHistory.objects.create(
            shipment=locked,
            old_status=old_status,
            new_status=new_status,
            changed_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
            note=(note or "").strip(),
        )

    # Keep order status synced.
    try:
        if new_status == OrderShipment.Status.SHIPPED and order.status in {Order.Status.PLACED, Order.Status.CONFIRMED}:
            if order.status == Order.Status.PLACED:
                change_order_status(order, Order.Status.CONFIRMED)
            change_order_status(order, Order.Status.SHIPPED)
        elif new_status == OrderShipment.Status.DELIVERED and order.status != Order.Status.DELIVERED:
            if order.status == Order.Status.PLACED:
                change_order_status(order, Order.Status.CONFIRMED)
            if order.status == Order.Status.CONFIRMED:
                change_order_status(order, Order.Status.SHIPPED)
            change_order_status(order, Order.Status.DELIVERED)
    except OrderError:
        pass

    # Delivery of a COD order marks it as Paid.
    if new_status == OrderShipment.Status.DELIVERED and order.payment_method == Order.PaymentMethod.COD:
        Order.objects.filter(pk=order.pk).update(payment_status=Order.PaymentStatus.PAID)

    broadcast_user_order_update(
        user_id=order.user_id,
        order_number=order.order_number,
        status=order.status,
    )
    return locked


def mark_consignment_received(shipment: ConsignmentShipment) -> ConsignmentShipment:
    shipment.status = ConsignmentShipment.Status.RECEIVED
    shipment.save(update_fields=["status", "updated_at"])
    broadcast_user_consignment_update(
        user_id=shipment.item.seller_id,
        item_id=shipment.item_id,
        status=shipment.item.status,
    )
    return shipment
