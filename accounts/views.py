"""Account views: sign up, email login, logout, password reset/change, profile, addresses, wishlist."""
import time

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from catalog.models import Product

from .forms import (
    AddressForm,
    EmailLoginForm,
    ProfileForm,
    SignUpForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from .models import Address, WishlistItem

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 300


def _login_cache_key(request: HttpRequest, email: str) -> str:
    ip = request.META.get("REMOTE_ADDR", "unknown")
    return f"tcv_login_attempts:{ip}:{email.lower()}"


def signup_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("accounts:index")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="accounts.backends.EmailOrUsernameBackend")
            messages.success(request, "Welcome! Your account has been created.")
            return redirect("accounts:index")
        messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form})


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("accounts:index")

    next_url = request.GET.get("next") or request.POST.get("next") or ""
    if next_url and not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = ""

    if request.method == "POST":
        email_attempted = (request.POST.get("email") or "").strip().lower()
        cache_key = _login_cache_key(request, email_attempted or "empty")
        attempt_info = cache.get(cache_key, {"count": 0, "until": 0})
        now = time.time()

        if attempt_info["until"] > now:
            wait_min = max(1, int((attempt_info["until"] - now) // 60) + 1)
            form = EmailLoginForm(request=request, data=request.POST)
            messages.error(
                request,
                f"Too many wrong tries. Please wait {wait_min} minute(s) and try again.",
            )
            return render(request, "accounts/login.html", {"form": form, "next": next_url}, status=429)

        form = EmailLoginForm(request=request, data=request.POST)
        if form.is_valid():
            cache.delete(cache_key)
            # Save the guest session key before login() cycles the session.
            pre_login_key = request.session.session_key
            if pre_login_key:
                request.session["pre_login_session_key"] = pre_login_key
            login(request, form.get_user())
            messages.success(request, "You are now logged in.")
            return redirect(next_url or "accounts:index")

        new_count = attempt_info["count"] + 1
        lock_until = now + LOGIN_LOCKOUT_SECONDS if new_count >= LOGIN_MAX_ATTEMPTS else 0
        cache.set(cache_key, {"count": new_count, "until": lock_until}, timeout=LOGIN_LOCKOUT_SECONDS)
        if lock_until:
            messages.error(
                request,
                "Too many wrong tries. Login is paused for 5 minutes for your safety.",
            )
        else:
            remaining = LOGIN_MAX_ATTEMPTS - new_count
            messages.error(
                request,
                f"Could not log in. You have {remaining} try/tries left.",
            )
    else:
        form = EmailLoginForm(request=request)

    return render(request, "accounts/login.html", {"form": form, "next": next_url})


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("core:home")


class CustomPasswordResetView(PasswordResetView):
    """Never reveal whether an email exists in the system."""

    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


@login_required
def account_home(request: HttpRequest) -> HttpResponse:
    address_count = Address.objects.filter(user=request.user).count()
    wishlist_count = WishlistItem.objects.filter(user=request.user).exclude(
        product__status=Product.Status.DRAFT
    ).count()
    default_address = Address.objects.filter(user=request.user, is_default=True).first()
    return render(
        request,
        "accounts/dashboard.html",
        {
            "address_count": address_count,
            "wishlist_count": wishlist_count,
            "default_address": default_address,
        },
    )


@login_required
def profile_edit(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been saved.")
            return redirect("accounts:profile")
        messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = ProfileForm(instance=request.user)

    return render(request, "accounts/profile.html", {"form": form})


@login_required
def password_change_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = StyledPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Your password has been updated.")
            return redirect("accounts:index")
        messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = StyledPasswordChangeForm(request.user)

    return render(request, "accounts/password_change.html", {"form": form})


@login_required
def address_list(request: HttpRequest) -> HttpResponse:
    addresses = Address.objects.filter(user=request.user)
    return render(request, "accounts/address_list.html", {"addresses": addresses})


@login_required
def address_create(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            if not Address.objects.filter(user=request.user).exists():
                address.is_default = True
            address.save()
            messages.success(request, "Address added.")
            return redirect("accounts:addresses")
        messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = AddressForm(initial={"full_name": request.user.get_full_name(), "phone": request.user.phone})

    return render(request, "accounts/address_form.html", {"form": form, "title": "Add Address"})


@login_required
def address_edit(request: HttpRequest, pk: int) -> HttpResponse:
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == "POST":
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, "Address updated.")
            return redirect("accounts:addresses")
        messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = AddressForm(instance=address)

    return render(request, "accounts/address_form.html", {"form": form, "title": "Edit Address", "address": address})


@login_required
@require_POST
def address_delete(request: HttpRequest, pk: int) -> HttpResponse:
    address = get_object_or_404(Address, pk=pk, user=request.user)
    was_default = address.is_default
    address.delete()
    if was_default:
        replacement = Address.objects.filter(user=request.user).first()
        if replacement:
            replacement.is_default = True
            replacement.save()
    messages.success(request, "Address removed.")
    return redirect("accounts:addresses")


@login_required
@require_POST
def address_set_default(request: HttpRequest, pk: int) -> HttpResponse:
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.is_default = True
    address.save()
    messages.success(request, "Default address updated.")
    return redirect("accounts:addresses")


def _wishlist_items_for(user):
    return list(
        WishlistItem.objects.filter(user=user)
        .exclude(product__status=Product.Status.DRAFT)
        .select_related("product", "product__brand", "product__category")
        .prefetch_related("product__images")
    )


@login_required
def wishlist_view(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "accounts/wishlist.html",
        {"items": _wishlist_items_for(request.user)},
    )


@login_required
def wishlist_partial(request: HttpRequest) -> HttpResponse:
    """Return wishlist cards HTML for live WebSocket status updates."""
    return render(
        request,
        "accounts/partials/wishlist_items.html",
        {"items": _wishlist_items_for(request.user)},
    )


@login_required
@require_POST
def wishlist_add(request: HttpRequest, product_id: int) -> HttpResponse:
    product = get_object_or_404(Product.objects.public(), pk=product_id)
    _, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
    if created:
        messages.success(request, f"Saved '{product.name}' to your wishlist.")
    else:
        messages.info(request, f"'{product.name}' is already in your wishlist.")

    next_url = request.POST.get("next") or product.get_absolute_url()
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = product.get_absolute_url()
    return redirect(next_url)


@login_required
@require_POST
def wishlist_remove(request: HttpRequest, product_id: int) -> HttpResponse:
    WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
    messages.success(request, "Removed item from your wishlist.")

    next_url = request.POST.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("accounts:wishlist")
