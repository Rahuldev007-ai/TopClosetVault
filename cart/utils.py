"""Helpers for retrieving and merging guest/user carts."""
from catalog.models import Product

from .models import Cart, CartItem


def get_or_create_cart(request) -> Cart:
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        return cart

    if not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key
    cart, _ = Cart.objects.get_or_create(session_key=session_key, user=None)
    return cart


def get_cart_count(request) -> int:
    try:
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        elif request.session.session_key:
            cart = Cart.objects.filter(session_key=request.session.session_key, user=None).first()
        else:
            return 0
        if not cart:
            return 0
        return cart.items.filter(product__status=Product.Status.AVAILABLE).count()
    except Exception:
        return 0


def merge_session_cart_into_user_cart(session_key: str | None, user) -> None:
    if not session_key or not user or not user.is_authenticated:
        return

    guest_cart = Cart.objects.filter(session_key=session_key, user=None).first()
    if not guest_cart:
        return

    user_cart, _ = Cart.objects.get_or_create(user=user)
    for item in guest_cart.items.select_related("product"):
        if item.product.status == Product.Status.AVAILABLE:
            CartItem.objects.get_or_create(cart=user_cart, product=item.product)
    guest_cart.delete()
