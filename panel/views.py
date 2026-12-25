"""Staff-only login, access decorator, dashboard, and management views."""
import time
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from catalog.models import Brand, Category, Product
from consignments.models import ConsignmentItem
from core.models import (
    FAQ,
    ChatConversation,
    ContactMessage,
    ContactMessageStatusHistory,
    HomeBanner,
    HowItWorksStep,
    SiteSettings,
    TrustPoint,
)
from core.realtime import broadcast_user_message_update
from orders.models import Order, Payment
from orders.services import OrderError, change_order_status
from shipping.models import ConsignmentShipment, OrderShipment

User = get_user_model()
PANEL_MAX_ATTEMPTS = 5
PANEL_LOCK_SECONDS = 300


def staff_required(view_func):
    """Redirect anonymous users to /panel/login/; show 403 to non-staff users."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"/panel/login/?next={request.get_full_path()}")
        if not (request.user.is_active and request.user.is_staff):
            return render(request, "panel/403.html", status=403)
        return view_func(request, *args, **kwargs)

    return _wrapped


def _lock_key(request: HttpRequest, email: str) -> str:
    ip = request.META.get("REMOTE_ADDR", "unknown")
    return f"tcv_panel_login:{ip}:{email.lower()}"


def panel_login(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("panel:dashboard")

    next_url = request.GET.get("next") or request.POST.get("next") or ""
    if next_url and not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = ""

    error = ""
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        key = _lock_key(request, email or "empty")
        info = cache.get(key, {"count": 0, "until": 0})
        now = time.time()

        if info["until"] > now:
            return render(
                request,
                "panel/login.html",
                {"error": "Too many wrong tries. Please wait 5 minutes and try again.", "next": next_url},
                status=429,
            )

        user = authenticate(request, username=email, password=password)
        # Same generic error for wrong email, wrong password, or non-staff user.
        if user is not None and user.is_active and user.is_staff:
            cache.delete(key)
            login(request, user)
            return redirect(next_url or "panel:dashboard")

        new_count = info["count"] + 1
        lock_until = now + PANEL_LOCK_SECONDS if new_count >= PANEL_MAX_ATTEMPTS else 0
        cache.set(key, {"count": new_count, "until": lock_until}, timeout=PANEL_LOCK_SECONDS)
        error = (
            "Too many wrong tries. Login is paused for 5 minutes."
            if lock_until
            else "Email or password is incorrect."
        )

    return render(request, "panel/login.html", {"error": error, "next": next_url})


@require_POST
def panel_logout(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("panel:login")


@staff_required
def dashboard(request: HttpRequest) -> HttpResponse:
    paid_revenue = (
        Order.objects.filter(payment_status=Order.PaymentStatus.PAID)
        .exclude(status=Order.Status.CANCELLED)
        .aggregate(total=Sum("total_amount"))["total"]
        or 0
    )
    context = {
        "active_nav": "dashboard",
        "stats": {
            "users": User.objects.count(),
            "products": Product.objects.count(),
            "orders": Order.objects.count(),
            "revenue": paid_revenue,
            "pending_items": ConsignmentItem.objects.filter(
                status__in=[
                    ConsignmentItem.Status.SUBMITTED,
                    ConsignmentItem.Status.UNDER_REVIEW,
                    ConsignmentItem.Status.AUTHENTICITY_CHECK,
                ]
            ).count(),
            "unread_messages": ContactMessage.objects.filter(is_read=False).count(),
        },
        "recent_orders": Order.objects.select_related("user").order_by("-created_at")[:6],
        "recent_messages": ContactMessage.objects.order_by("-created_at")[:6],
    }
    return render(request, "panel/dashboard.html", context)


def _paginate(request: HttpRequest, queryset, per_page: int = 12):
    return Paginator(queryset, per_page).get_page(request.GET.get("page") or 1)


@staff_required
def products_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()
    qs = Product.objects.select_related("category", "brand").order_by("-created_at")
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(brand__name__icontains=q))
    if status:
        qs = qs.filter(status=status)
    return render(
        request,
        "panel/products.html",
        {"active_nav": "products", "page_obj": _paginate(request, qs), "q": q, "status": status, "statuses": Product.Status.choices},
    )


@staff_required
@require_POST
def product_delete(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("catalog.delete_product"):
        return render(request, "panel/403.html", status=403)
    obj = get_object_or_404(Product, pk=pk)
    obj.delete()
    messages.success(request, "Product deleted.")
    return redirect("panel:products")


@staff_required
def categories_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = Category.objects.order_by("sort_order", "name")
    if q:
        qs = qs.filter(name__icontains=q)
    return render(request, "panel/simple_list.html", {"active_nav": "categories", "title": "Categories", "add_url": "/admin/catalog/category/add/", "page_obj": _paginate(request, qs), "q": q, "edit_prefix": "/admin/catalog/category/"})


@staff_required
def brands_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = Brand.objects.order_by("name")
    if q:
        qs = qs.filter(name__icontains=q)
    return render(request, "panel/simple_list.html", {"active_nav": "brands", "title": "Brands", "add_url": "/admin/catalog/brand/add/", "page_obj": _paginate(request, qs), "q": q, "edit_prefix": "/admin/catalog/brand/"})


@staff_required
def orders_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()
    qs = Order.objects.select_related("user").order_by("-created_at")
    if q:
        qs = qs.filter(Q(order_number__icontains=q) | Q(user__email__icontains=q))
    if status:
        qs = qs.filter(status=status)
    return render(
        request,
        "panel/orders.html",
        {"active_nav": "orders", "page_obj": _paginate(request, qs), "q": q, "status": status, "statuses": Order.Status.choices},
    )


@staff_required
@require_POST
def order_status_update(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("orders.change_order"):
        return render(request, "panel/403.html", status=403)
    order = get_object_or_404(Order, pk=pk)
    new_status = (request.POST.get("status") or "").strip()
    try:
        change_order_status(order, new_status, by_user=False)
        messages.success(request, f"Order {order.order_number} updated.")
    except OrderError as exc:
        messages.error(request, str(exc))
    return redirect("panel:orders")


@staff_required
def payments_list(request: HttpRequest) -> HttpResponse:
    """Read-only list of payment records."""
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()
    qs = Payment.objects.select_related("order").order_by("-created_at")
    if q:
        qs = qs.filter(Q(order__order_number__icontains=q) | Q(razorpay_order_id__icontains=q) | Q(razorpay_payment_id__icontains=q))
    if status:
        qs = qs.filter(status=status)
    return render(
        request,
        "panel/payments.html",
        {"active_nav": "payments", "page_obj": _paginate(request, qs), "q": q, "status": status, "statuses": Payment.Status.choices},
    )


@staff_required
def shipping_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = OrderShipment.objects.select_related("order").order_by("-updated_at")
    if q:
        qs = qs.filter(Q(order__order_number__icontains=q) | Q(tracking_number__icontains=q))
    seller_shipments = ConsignmentShipment.objects.select_related("item").order_by("-updated_at")[:15]
    return render(
        request,
        "panel/shipping.html",
        {"active_nav": "shipping", "page_obj": _paginate(request, qs), "q": q, "seller_shipments": seller_shipments},
    )


@staff_required
def consignments_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()
    qs = ConsignmentItem.objects.select_related("seller", "category", "brand").order_by("-updated_at")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(seller__email__icontains=q))
    if status:
        qs = qs.filter(status=status)
    return render(
        request,
        "panel/consignments.html",
        {"active_nav": "consignments", "page_obj": _paginate(request, qs), "q": q, "status": status, "statuses": ConsignmentItem.Status.choices},
    )


@staff_required
def messages_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()
    qs = ContactMessage.objects.order_by("-created_at")
    if q:
        qs = qs.filter(Q(subject__icontains=q) | Q(email__icontains=q) | Q(reference_number__icontains=q))
    if status:
        qs = qs.filter(status=status)
    return render(
        request,
        "panel/messages.html",
        {"active_nav": "messages", "page_obj": _paginate(request, qs), "q": q, "status": status, "statuses": ContactMessage.Status.choices},
    )


@staff_required
@require_POST
def message_reply(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("core.change_contactmessage"):
        return render(request, "panel/403.html", status=403)
    msg = get_object_or_404(ContactMessage, pk=pk)
    old_status = msg.status
    new_status = (request.POST.get("status") or msg.status).strip()
    reply_text = (request.POST.get("admin_reply") or "").strip()
    if reply_text:
        msg.admin_reply = reply_text
        msg.replied_at = timezone.now()
        msg.is_read = True
    msg.status = new_status
    msg.save()
    if old_status != msg.status:
        ContactMessageStatusHistory.objects.create(
            contact_message=msg,
            old_status=old_status,
            new_status=msg.status,
            changed_by=request.user,
            note="Updated from staff panel.",
        )
    if msg.user_id:
        broadcast_user_message_update(msg.user_id, msg.reference_number, msg.status, bool(msg.admin_reply))
    messages.success(request, f"Updated message {msg.reference_number}.")
    return redirect("panel:messages")


@staff_required
def chats_list(request: HttpRequest) -> HttpResponse:
    qs = ChatConversation.objects.select_related("user").order_by("-updated_at")
    return render(request, "panel/chats.html", {"active_nav": "chats", "page_obj": _paginate(request, qs)})


@staff_required
def users_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = User.objects.order_by("-date_joined")
    if q:
        qs = qs.filter(Q(email__icontains=q) | Q(first_name__icontains=q) | Q(username__icontains=q))
    return render(request, "panel/users.html", {"active_nav": "users", "page_obj": _paginate(request, qs), "q": q})


@staff_required
@require_POST
def user_toggle_block(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("accounts.change_user"):
        return render(request, "panel/403.html", status=403)
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, "You cannot block yourself.")
        return redirect("panel:users")
    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    messages.success(request, f"User {'unblocked' if target.is_active else 'blocked'}.")
    return redirect("panel:users")


@staff_required
def content_overview(request: HttpRequest) -> HttpResponse:
    context = {
        "active_nav": "content",
        "site": SiteSettings.load(),
        "banners_count": HomeBanner.objects.count(),
        "steps_count": HowItWorksStep.objects.count(),
        "trust_count": TrustPoint.objects.count(),
        "faqs_count": FAQ.objects.count(),
    }
    return render(request, "panel/content.html", context)
