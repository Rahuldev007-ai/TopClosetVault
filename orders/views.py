"""Checkout, order success, My Orders, order detail, and cancellation views."""
import secrets
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.forms import AddressForm
from accounts.models import Address
from cart.utils import get_or_create_cart
from catalog.models import Product

from .models import Order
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

    if request.method == "POST":
        idempotency_key = (request.POST.get("idempotency_key") or "").strip()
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
                )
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
        },
    )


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
        Order.objects.prefetch_related("items"), order_number=order_number, user=request.user
    )
    return render(request, "orders/order_detail.html", {"order": order})


@login_required
def order_detail_partial(request: HttpRequest, order_number: str) -> HttpResponse:
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), order_number=order_number, user=request.user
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
