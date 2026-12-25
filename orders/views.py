"""Checkout, Razorpay Test Mode payment flow, webhook, orders, and cancellation views."""
import json
import secrets
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts.forms import AddressForm
from accounts.models import Address
from cart.utils import get_or_create_cart
from catalog.models import Product

from .models import Order, Payment, WebhookEvent
from .razorpay_service import (
    PaymentError,
    create_razorpay_order,
    mark_payment_failed,
    verify_and_mark_paid,
    verify_webhook_signature,
)
from .services import OrderError, change_order_status, place_order_from_cart


@login_required
def checkout_view(request: HttpRequest) -> HttpResponse:
    cart = get_or_create_cart(request)
    items = list(
        cart.items.select_related("product", "product__brand", "product__category").prefetch_related(
            "product__images"
        )
    )
    available_items = [i for i in items if i.product.status == Product.Status.AVAILABLE]
    if not available_items:
        messages.info(request, "Your cart has no available items. Please add an available item first.")
        return redirect("cart:index")

    addresses = list(Address.objects.filter(user=request.user))
    default_address = next((a for a in addresses if a.is_default), addresses[0] if addresses else None)
    total = sum((i.product.price for i in available_items), Decimal("0.00"))
    address_form = AddressForm(
        initial={"full_name": request.user.get_full_name(), "phone": request.user.phone}
    )
    online_enabled = bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)

    if request.method == "POST":
        idempotency_key = (request.POST.get("idempotency_key") or "").strip()
        payment_method = (request.POST.get("payment_method") or Order.PaymentMethod.COD).strip()
        if payment_method == Order.PaymentMethod.ONLINE and not online_enabled:
            messages.error(request, "Online payment is not set up yet. Please choose Cash on Delivery.")
            return redirect("orders:checkout")

        selected_address_id = (request.POST.get("address_id") or "").strip()
        address_data = None

        if selected_address_id and selected_address_id != "new":
            saved = Address.objects.filter(pk=selected_address_id, user=request.user).first()
            if not saved:
                messages.error(request, "Please choose a valid address.")
            else:
                address_data = {
                    "label": saved.label,
                    "full_name": saved.full_name,
                    "phone": saved.phone,
                    "street": saved.street,
                    "city": saved.city,
                    "state": saved.state,
                    "pincode": saved.pincode,
                }
        else:
            address_form = AddressForm(request.POST)
            if address_form.is_valid():
                new_addr = address_form.save(commit=False)
                new_addr.user = request.user
                if not addresses:
                    new_addr.is_default = True
                new_addr.save()
                address_data = {
                    "label": new_addr.label,
                    "full_name": new_addr.full_name,
                    "phone": new_addr.phone,
                    "street": new_addr.street,
                    "city": new_addr.city,
                    "state": new_addr.state,
                    "pincode": new_addr.pincode,
                }
            else:
                messages.error(request, "Please fix the address fields and try again.")

        if address_data:
            try:
                order = place_order_from_cart(
                    user=request.user,
                    cart=cart,
                    address_data=address_data,
                    idempotency_key=idempotency_key,
                    payment_method=payment_method,
                )
                if payment_method == Order.PaymentMethod.ONLINE:
                    return redirect("orders:pay", order_number=order.order_number)
                messages.success(request, f"Order {order.order_number} placed! Pay with Cash on Delivery.")
                return redirect("orders:success", order_number=order.order_number)
            except OrderError as exc:
                messages.error(request, str(exc))
                return redirect("cart:index")

    idempotency_key = secrets.token_hex(16)
    return render(
        request,
        "orders/checkout.html",
        {
            "items": available_items,
            "total": total,
            "addresses": addresses,
            "default_address": default_address,
            "address_form": address_form,
            "idempotency_key": idempotency_key,
            "online_enabled": online_enabled,
        },
    )


@login_required
def pay_order(request: HttpRequest, order_number: str) -> HttpResponse:
    """Create a Razorpay test order (if needed) and open Razorpay Checkout."""
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "payments"),
        order_number=order_number,
        user=request.user,
    )
    if order.payment_status == Order.PaymentStatus.PAID:
        return redirect("orders:success", order_number=order.order_number)
    if order.payment_method != Order.PaymentMethod.ONLINE:
        return redirect("orders:detail", order_number=order.order_number)

    if order.status == Order.Status.CANCELLED:
        messages.error(request, "This order is cancelled or its 15-minute hold expired.")
        return redirect("orders:payment_failed", order_number=order.order_number)

    if order.reservation_expires_at and order.reservation_expires_at <= timezone.now():
        messages.warning(request, "Your 15-minute reservation has expired. Please check your order status.")
        return redirect("orders:payment_pending", order_number=order.order_number)

    payment = order.payments.filter(status=Payment.Status.CREATED).first()
    if not payment:
        try:
            payment = create_razorpay_order(order)
        except PaymentError as exc:
            messages.error(request, str(exc))
            return redirect("orders:payment_failed", order_number=order.order_number)
        except Exception:
            messages.error(request, "Could not start online payment. Please try again.")
            return redirect("orders:payment_failed", order_number=order.order_number)

    return render(
        request,
        "orders/pay.html",
        {
            "order": order,
            "payment": payment,
            # Publishable TEST key only — never send secrets to frontend.
            "razorpay_key_id": settings.RAZORPAY_KEY_ID,
            "site_name": "TopClosetVault",
        },
    )


@login_required
@require_POST
def verify_payment(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    razorpay_order_id = (request.POST.get("razorpay_order_id") or "").strip()
    razorpay_payment_id = (request.POST.get("razorpay_payment_id") or "").strip()
    razorpay_signature = (request.POST.get("razorpay_signature") or "").strip()

    if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
        messages.error(request, "Payment details were incomplete. Please try again.")
        return redirect("orders:payment_failed", order_number=order.order_number)

    # Confirm the submitted Razorpay order belongs to this user's order.
    if not order.payments.filter(razorpay_order_id=razorpay_order_id).exists():
        messages.error(request, "Payment order does not match this order.")
        return redirect("orders:payment_failed", order_number=order.order_number)

    try:
        updated = verify_and_mark_paid(
            razorpay_order_id=razorpay_order_id,
            razorpay_payment_id=razorpay_payment_id,
            razorpay_signature=razorpay_signature,
            verify_signature=True,
        )
        if updated.payment_status == Order.PaymentStatus.REFUND_NEEDED:
            messages.warning(
                request,
                "Payment was received, but this item is no longer available. Our team will refund it.",
            )
            return redirect("orders:payment_pending", order_number=order.order_number)
        messages.success(request, f"Payment successful for order {order.order_number}!")
        return redirect("orders:success", order_number=order.order_number)
    except PaymentError as exc:
        mark_payment_failed(razorpay_order_id, reason=str(exc))
        messages.error(request, str(exc))
        return redirect("orders:payment_failed", order_number=order.order_number)


@login_required
def payment_failed(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number, user=request.user)
    return render(request, "orders/payment_failed.html", {"order": order})


@login_required
def payment_pending(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number, user=request.user)
    return render(request, "orders/payment_pending.html", {"order": order})


@csrf_exempt
@require_POST
def razorpay_webhook(request: HttpRequest) -> HttpResponse:
    """Handle Razorpay webhooks safely using the raw request body."""
    signature = request.META.get("HTTP_X_RAZORPAY_SIGNATURE", "")
    raw_body = request.body
    try:
        verify_webhook_signature(raw_body, signature)
    except PaymentError:
        return JsonResponse({"error": "invalid signature"}, status=400)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except ValueError:
        return JsonResponse({"error": "invalid json"}, status=400)

    event_type = payload.get("event", "")
    event_id = request.META.get("HTTP_X_RAZORPAY_EVENT_ID") or payload.get("id") or ""
    if event_id:
        try:
            with transaction.atomic():
                WebhookEvent.objects.create(event_id=event_id, event_type=event_type)
        except IntegrityError:
            # Already processed: ignore repeated delivery safely.
            return JsonResponse({"status": "duplicate_ignored"})

    entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    rzp_order_id = entity.get("order_id") or payload.get("payload", {}).get("order", {}).get("entity", {}).get("id", "")
    rzp_payment_id = entity.get("id", "")
    amount_paise = entity.get("amount")

    if event_type in {"payment.captured", "order.paid"} and rzp_order_id:
        try:
            verify_and_mark_paid(
                razorpay_order_id=rzp_order_id,
                razorpay_payment_id=rzp_payment_id or "webhook",
                razorpay_signature="",
                paid_amount_paise=amount_paise,
                verify_signature=False,
            )
        except PaymentError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
    elif event_type == "payment.failed" and rzp_order_id:
        mark_payment_failed(rzp_order_id, reason=entity.get("error_description", "Payment failed"))

    return JsonResponse({"status": "ok"})


@login_required
def order_success(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), order_number=order_number, user=request.user
    )
    return render(request, "orders/order_success.html", {"order": order})


@login_required
def order_list(request: HttpRequest) -> HttpResponse:
    orders = list(Order.objects.filter(user=request.user).prefetch_related("items"))
    return render(request, "orders/order_list.html", {"orders": orders})


@login_required
def order_list_partial(request: HttpRequest) -> HttpResponse:
    orders = list(Order.objects.filter(user=request.user).prefetch_related("items"))
    return render(request, "orders/partials/order_list_body.html", {"orders": orders})


@login_required
def order_detail(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(
        Order.objects.select_related("shipment").prefetch_related("items", "shipment__history__changed_by"),
        order_number=order_number,
        user=request.user,
    )
    return render(request, "orders/order_detail.html", {"order": order})


@login_required
def order_detail_partial(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(
        Order.objects.select_related("shipment").prefetch_related("items", "shipment__history__changed_by"),
        order_number=order_number,
        user=request.user,
    )
    return render(request, "orders/partials/order_detail_body.html", {"order": order})


@login_required
@require_POST
def order_cancel(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    try:
        change_order_status(order, Order.Status.CANCELLED, by_user=True)
        messages.success(request, f"Order {order.order_number} has been cancelled. Items are available again.")
    except OrderError as exc:
        messages.error(request, str(exc))
    return redirect("orders:detail", order_number=order.order_number)
