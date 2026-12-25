"""Atomic, SQLite-safe order placement and status transitions."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from cart.models import CartItem
from catalog.models import Product
from core.realtime import (
    broadcast_admin_order_notification,
    broadcast_public_update,
    broadcast_user_order_update,
)

from .models import Order, OrderItem


class OrderError(Exception):
    """Friendly business error shown to the user."""


def place_order_from_cart(
    user,
    cart,
    address_data: dict,
    idempotency_key: str,
    payment_method: str = Order.PaymentMethod.COD,
) -> Order:
    """Create an order atomically and reserve every item so two users cannot buy the same product."""
    # Double-click safety: return the existing order if this key was already used.
    if idempotency_key:
        existing = Order.objects.filter(user=user, idempotency_key=idempotency_key).first()
        if existing:
            return existing

    if payment_method not in {Order.PaymentMethod.COD, Order.PaymentMethod.ONLINE}:
        payment_method = Order.PaymentMethod.COD

    is_online = payment_method == Order.PaymentMethod.ONLINE
    payment_status = Order.PaymentStatus.PENDING if is_online else Order.PaymentStatus.UNPAID
    expires_at = (
        timezone.now() + timedelta(minutes=getattr(settings, "RESERVATION_MINUTES", 15))
        if is_online
        else None
    )

    with transaction.atomic():
        cart_items = list(
            CartItem.objects.filter(cart=cart).select_related("product", "product__brand", "product__category")
        )
        if not cart_items:
            raise OrderError("Your cart is empty. Please add a product first.")

        reserved_products = []
        total = Decimal("0.00")

        for item in cart_items:
            product = item.product
            # Conditional SQLite-safe atomic update: only succeeds if still AVAILABLE.
            updated = Product.objects.filter(
                pk=product.pk, status=Product.Status.AVAILABLE
            ).update(status=Product.Status.RESERVED)
            if updated != 1:
                raise OrderError(
                    f"Sorry, '{product.name}' is no longer available. Please remove it from your cart and try again."
                )
            reserved_products.append(product)
            total += product.price

        from shipping.services import calculate_shipping_charge, is_pincode_serviceable

        if not is_pincode_serviceable(address_data.get("pincode", "")):
            raise OrderError("Sorry, we do not deliver to this PIN code yet.")

        shipping_charge = calculate_shipping_charge(total)
        grand_total = total + shipping_charge

        order = Order.objects.create(
            user=user,
            status=Order.Status.PLACED,
            payment_method=payment_method,
            payment_status=payment_status,
            reservation_expires_at=expires_at,
            shipping_charge=shipping_charge,
            total_amount=grand_total,
            idempotency_key=idempotency_key or None,
            shipping_label=address_data["label"],
            shipping_full_name=address_data["full_name"],
            shipping_phone=address_data["phone"],
            shipping_street=address_data["street"],
            shipping_city=address_data["city"],
            shipping_state=address_data["state"],
            shipping_pincode=address_data["pincode"],
        )

        for product in reserved_products:
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                brand_name=product.brand.name,
                category_name=product.category.name,
                condition_label=product.get_condition_display(),
                price=product.price,
            )

        # Clear cart after reserving.
        CartItem.objects.filter(cart=cart).delete()

    # Broadcast live updates after the transaction commits.
    broadcast_public_update("product", action="reserved")
    broadcast_admin_order_notification(
        order_number=order.order_number,
        customer_name=user.display_name,
        total_amount=f"₹{order.total_amount:,.0f}",
    )
    broadcast_user_order_update(user_id=user.pk, order_number=order.order_number, status=order.status)
    return order


def change_order_status(order: Order, new_status: str, *, by_user: bool = False) -> Order:
    """Validate and apply an order status change, syncing product statuses atomically."""
    if by_user and new_status != Order.Status.CANCELLED:
        raise OrderError("You can only cancel an order before it is shipped.")

    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        if locked.status == new_status:
            return locked
        if not locked.can_transition_to(new_status):
            raise OrderError(
                f"Cannot change order from {locked.get_status_display()} to {dict(Order.Status.choices).get(new_status, new_status)}."
            )

        locked.status = new_status
        locked.save(update_fields=["status", "updated_at"])

        product_ids = list(
            locked.items.exclude(product_id__isnull=True).values_list("product_id", flat=True)
        )
        if product_ids:
            if new_status == Order.Status.CANCELLED:
                Product.objects.filter(pk__in=product_ids).update(status=Product.Status.AVAILABLE)
            elif new_status == Order.Status.DELIVERED:
                Product.objects.filter(pk__in=product_ids).update(status=Product.Status.SOLD)
                if locked.payment_method == Order.PaymentMethod.COD:
                    locked.payment_status = Order.PaymentStatus.PAID
                    locked.save(update_fields=["payment_status", "updated_at"])
                from consignments.services import record_earning_for_sold_product

                for prod in Product.objects.filter(pk__in=product_ids):
                    record_earning_for_sold_product(prod, order_number=locked.order_number)

    broadcast_public_update("product", action="status_changed")
    broadcast_user_order_update(user_id=locked.user_id, order_number=locked.order_number, status=locked.status)
    return locked
