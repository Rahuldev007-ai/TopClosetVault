from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import WishlistItem
from catalog.models import Product

from .models import CartItem
from .utils import get_or_create_cart


def _cart_context(request: HttpRequest) -> dict:
    cart = get_or_create_cart(request)
    items = list(
        cart.items.select_related("product", "product__brand", "product__category").prefetch_related(
            "product__images"
        )
    )
    available_items = [i for i in items if i.product.status == Product.Status.AVAILABLE]
    unavailable_items = [i for i in items if i.product.status != Product.Status.AVAILABLE]
    total = sum((i.product.price for i in available_items), Decimal("0.00"))
    return {
        "cart": cart,
        "available_items": available_items,
        "unavailable_items": unavailable_items,
        "total": total,
    }


def cart_view(request: HttpRequest) -> HttpResponse:
    return render(request, "cart/cart.html", _cart_context(request))


def cart_partial(request: HttpRequest) -> HttpResponse:
    return render(request, "cart/partials/cart_body.html", _cart_context(request))


@require_POST
def cart_add(request: HttpRequest, product_id: int) -> HttpResponse:
    product = get_object_or_404(Product.objects.public(), pk=product_id)
    if product.status != Product.Status.AVAILABLE:
        messages.error(request, f"Sorry, '{product.name}' is not available right now.")
        return redirect(product.get_absolute_url())

    cart = get_or_create_cart(request)
    _, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if created:
        messages.success(request, f"Added '{product.name}' to your cart.")
    else:
        messages.info(request, f"'{product.name}' is already in your cart (quantity is always 1).")

    next_url = request.POST.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("cart:index")


@require_POST
def cart_remove(request: HttpRequest, product_id: int) -> HttpResponse:
    cart = get_or_create_cart(request)
    CartItem.objects.filter(cart=cart, product_id=product_id).delete()
    messages.success(request, "Removed item from your cart.")
    return redirect("cart:index")


@login_required
@require_POST
def cart_move_to_wishlist(request: HttpRequest, product_id: int) -> HttpResponse:
    cart = get_or_create_cart(request)
    item = get_object_or_404(CartItem, cart=cart, product_id=product_id)
    product = item.product
    if product.status != Product.Status.DRAFT:
        WishlistItem.objects.get_or_create(user=request.user, product=product)
    item.delete()
    messages.success(request, f"Moved '{product.name}' to your wishlist.")
    return redirect("cart:index")
