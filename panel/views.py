"""Staff-only login, dashboard, and self-contained AJAX CRUD views inside /panel/."""
import time
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q, Sum
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from authenticity.models import AuthenticityCheck
from catalog.models import Brand, Category, Product, ProductImage
from consignments.models import ConsignmentItem, SellerEarning
from consignments.services import (
    ConsignmentError,
    create_catalog_product_from_consignment,
    mark_earning_paid,
    transition_item_status,
)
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
from core.realtime import broadcast_admin_dashboard_refresh, broadcast_user_message_update
from orders.models import Order, OrderItem, Payment
from orders.services import OrderError, change_order_status
from shipping.models import ConsignmentShipment, OrderShipment, ServiceablePincode, ShippingSettings
from shipping.services import ShippingError, mark_consignment_received, update_order_shipment_status
from valuation.models import ValuationOffer

from .forms import (
    AuthenticityPanelForm,
    BrandPanelForm,
    CategoryPanelForm,
    FAQPanelForm,
    HomeBannerPanelForm,
    OrderShipmentPanelForm,
    PincodePanelForm,
    ProductImagePanelForm,
    ProductPanelForm,
    ShippingSettingsPanelForm,
    SiteSettingsPanelForm,
    StepPanelForm,
    TrustPointPanelForm,
    UserPanelForm,
    ValuationPanelForm,
)

User = get_user_model()
PANEL_MAX_ATTEMPTS = 5
PANEL_LOCK_SECONDS = 300


def _is_ajax(request: HttpRequest) -> bool:
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _check_conflict(request: HttpRequest, instance) -> bool:
    """Return True if another staff user updated this record since the form loaded."""
    token = (request.POST.get("_updated_at") or "").strip()
    if not token or not hasattr(instance, "updated_at") or not instance.updated_at:
        return False
    return token != instance.updated_at.isoformat()


def _ajax_form_response(ok: bool, message: str, *, status: int = 200, errors=None, redirect_url: str = ""):
    payload = {"ok": ok, "message": message}
    if errors is not None:
        payload["errors"] = errors
    if redirect_url:
        payload["redirect"] = redirect_url
    return JsonResponse(payload, status=status)


def staff_required(view_func):
    """Redirect anonymous users to /panel/login/; show 403 to non-staff users."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs):
        if not request.user.is_authenticated:
            if _is_ajax(request):
                return JsonResponse({"ok": False, "message": "Please log in again.", "redirect": "/panel/login/"}, status=401)
            return redirect(f"/panel/login/?next={request.get_full_path()}")
        if not (request.user.is_active and request.user.is_staff):
            if _is_ajax(request):
                return JsonResponse({"ok": False, "message": "Staff access only."}, status=403)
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


def _paginate(request: HttpRequest, queryset, per_page: int = 12):
    return Paginator(queryset, per_page).get_page(request.GET.get("page") or 1)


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


# ---------------- Products & Images ----------------
@staff_required
def products_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()
    qs = Product.objects.select_related("category", "brand").prefetch_related("images").order_by("-created_at")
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
def product_edit(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    instance = get_object_or_404(Product, pk=pk) if pk else None
    perm = "catalog.change_product" if instance else "catalog.add_product"
    if not request.user.has_perm(perm):
        return render(request, "panel/403.html", status=403)

    if request.method == "POST":
        if instance and _check_conflict(request, instance):
            msg = "Someone else updated this product. Please reload before saving."
            if _is_ajax(request):
                return _ajax_form_response(False, msg, status=409)
            messages.warning(request, msg)
            return redirect("panel:product_edit", pk=instance.pk)

        form = ProductPanelForm(request.POST, instance=instance)
        if form.is_valid():
            saved = form.save()
            broadcast_admin_dashboard_refresh()
            msg = "Product updated." if instance else "Product added."
            if _is_ajax(request):
                return _ajax_form_response(True, msg, redirect_url=f"/panel/products/{saved.pk}/edit/")
            messages.success(request, msg)
            return redirect("panel:product_edit", pk=saved.pk)
        if _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
        messages.error(request, "Please fix the marked fields.")
    else:
        form = ProductPanelForm(instance=instance)

    image_form = ProductImagePanelForm()
    return render(
        request,
        "panel/product_form.html",
        {
            "active_nav": "products",
            "form": form,
            "image_form": image_form,
            "product": instance,
            "images": list(instance.images.all()) if instance else [],
            "updated_token": instance.updated_at.isoformat() if instance and instance.updated_at else "",
        },
    )


@staff_required
@require_POST
def product_image_add(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("catalog.add_productimage"):
        return _ajax_form_response(False, "Not allowed.", status=403)
    product = get_object_or_404(Product, pk=pk)
    form = ProductImagePanelForm(request.POST, request.FILES)
    if form.is_valid():
        img = form.save(commit=False)
        img.product = product
        img.save()
        messages.success(request, "Photo added.")
        if _is_ajax(request):
            return _ajax_form_response(True, "Photo added.", redirect_url=f"/panel/products/{product.pk}/edit/")
        return redirect("panel:product_edit", pk=product.pk)
    if _is_ajax(request):
        return _ajax_form_response(False, "Could not upload photo.", status=400, errors=form.errors)
    messages.error(request, "Could not upload photo.")
    return redirect("panel:product_edit", pk=product.pk)


@staff_required
@require_POST
def product_image_delete(request: HttpRequest, image_pk: int) -> HttpResponse:
    if not request.user.has_perm("catalog.delete_productimage"):
        return _ajax_form_response(False, "Not allowed.", status=403)
    img = get_object_or_404(ProductImage, pk=image_pk)
    product_pk = img.product_id
    img.delete()
    if _is_ajax(request):
        return _ajax_form_response(True, "Photo deleted.", redirect_url=f"/panel/products/{product_pk}/edit/")
    messages.success(request, "Photo deleted.")
    return redirect("panel:product_edit", pk=product_pk)


@staff_required
@require_POST
def product_delete(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("catalog.delete_product"):
        return render(request, "panel/403.html", status=403)
    obj = get_object_or_404(Product, pk=pk)
    if OrderItem.objects.filter(product=obj).exists():
        # Safe rule: do not delete products linked to orders; mark inactive (Draft).
        obj.status = Product.Status.DRAFT
        obj.save(update_fields=["status", "updated_at"])
        msg = "Product is linked to an order, so it was hidden (set to Draft) instead of deleted."
    else:
        obj.delete()
        msg = "Product deleted."
    broadcast_admin_dashboard_refresh()
    if _is_ajax(request):
        return _ajax_form_response(True, msg)
    messages.success(request, msg)
    return redirect("panel:products")


# ---------------- Categories ----------------
@staff_required
def categories_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = Category.objects.order_by("sort_order", "name")
    if q:
        qs = qs.filter(name__icontains=q)
    return render(
        request,
        "panel/simple_list.html",
        {
            "active_nav": "categories",
            "title": "Categories",
            "add_url": "/panel/categories/add/",
            "edit_prefix": "/panel/categories/",
            "delete_prefix": "/panel/categories/",
            "page_obj": _paginate(request, qs),
            "q": q,
        },
    )


@staff_required
def category_edit(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    instance = get_object_or_404(Category, pk=pk) if pk else None
    perm = "catalog.change_category" if instance else "catalog.add_category"
    if not request.user.has_perm(perm):
        return render(request, "panel/403.html", status=403)
    if request.method == "POST":
        if instance and _check_conflict(request, instance):
            return _ajax_form_response(False, "Someone else updated this category. Reload first.", status=409)
        form = CategoryPanelForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            form.save()
            broadcast_admin_dashboard_refresh()
            msg = "Category updated." if instance else "Category added."
            if _is_ajax(request):
                return _ajax_form_response(True, msg, redirect_url="/panel/categories/")
            messages.success(request, msg)
            return redirect("panel:categories")
        if _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    else:
        form = CategoryPanelForm(instance=instance)
    return render(
        request,
        "panel/generic_form.html",
        {
            "active_nav": "categories",
            "title": "Edit Category" if instance else "Add Category",
            "back_url": "/panel/categories/",
            "form": form,
            "updated_token": instance.updated_at.isoformat() if instance and instance.updated_at else "",
        },
    )


@staff_required
@require_POST
def category_delete(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("catalog.delete_category"):
        return render(request, "panel/403.html", status=403)
    obj = get_object_or_404(Category, pk=pk)
    try:
        obj.delete()
        msg = "Category deleted."
    except ProtectedError:
        obj.is_active = False
        obj.save(update_fields=["is_active", "updated_at"])
        msg = "Category is used by products, so it was turned off instead of deleted."
    broadcast_admin_dashboard_refresh()
    if _is_ajax(request):
        return _ajax_form_response(True, msg)
    messages.success(request, msg)
    return redirect("panel:categories")


# ---------------- Brands ----------------
@staff_required
def brands_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = Brand.objects.order_by("name")
    if q:
        qs = qs.filter(name__icontains=q)
    return render(
        request,
        "panel/simple_list.html",
        {
            "active_nav": "brands",
            "title": "Brands",
            "add_url": "/panel/brands/add/",
            "edit_prefix": "/panel/brands/",
            "delete_prefix": "/panel/brands/",
            "page_obj": _paginate(request, qs),
            "q": q,
        },
    )


@staff_required
def brand_edit(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    instance = get_object_or_404(Brand, pk=pk) if pk else None
    perm = "catalog.change_brand" if instance else "catalog.add_brand"
    if not request.user.has_perm(perm):
        return render(request, "panel/403.html", status=403)
    if request.method == "POST":
        if instance and _check_conflict(request, instance):
            return _ajax_form_response(False, "Someone else updated this brand. Reload first.", status=409)
        form = BrandPanelForm(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            broadcast_admin_dashboard_refresh()
            msg = "Brand updated." if instance else "Brand added."
            if _is_ajax(request):
                return _ajax_form_response(True, msg, redirect_url="/panel/brands/")
            messages.success(request, msg)
            return redirect("panel:brands")
        if _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    else:
        form = BrandPanelForm(instance=instance)
    return render(
        request,
        "panel/generic_form.html",
        {
            "active_nav": "brands",
            "title": "Edit Brand" if instance else "Add Brand",
            "back_url": "/panel/brands/",
            "form": form,
            "updated_token": instance.updated_at.isoformat() if instance and instance.updated_at else "",
        },
    )


@staff_required
@require_POST
def brand_delete(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("catalog.delete_brand"):
        return render(request, "panel/403.html", status=403)
    obj = get_object_or_404(Brand, pk=pk)
    try:
        obj.delete()
        msg = "Brand deleted."
    except ProtectedError:
        obj.is_active = False
        obj.save(update_fields=["is_active", "updated_at"])
        msg = "Brand is used by products, so it was turned off instead of deleted."
    broadcast_admin_dashboard_refresh()
    if _is_ajax(request):
        return _ajax_form_response(True, msg)
    messages.success(request, msg)
    return redirect("panel:brands")


# ---------------- Orders & Payments ----------------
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
def order_detail_panel(request: HttpRequest, pk: int) -> HttpResponse:
    order = get_object_or_404(
        Order.objects.select_related("user", "shipment").prefetch_related("items", "payments"),
        pk=pk,
    )
    shipment = getattr(order, "shipment", None)
    return render(
        request,
        "panel/order_detail.html",
        {"active_nav": "orders", "order": order, "shipment": shipment, "statuses": Order.Status.choices},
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
        broadcast_admin_dashboard_refresh()
        msg = f"Order {order.order_number} updated."
        if _is_ajax(request):
            return _ajax_form_response(True, msg)
        messages.success(request, msg)
    except OrderError as exc:
        if _is_ajax(request):
            return _ajax_form_response(False, str(exc), status=400)
        messages.error(request, str(exc))
    return redirect("panel:orders")


@staff_required
def payments_list(request: HttpRequest) -> HttpResponse:
    """Strictly read-only payment records."""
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


# ---------------- Shipping ----------------
@staff_required
def shipping_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = OrderShipment.objects.select_related("order").order_by("-updated_at")
    if q:
        qs = qs.filter(Q(order__order_number__icontains=q) | Q(tracking_number__icontains=q))
    seller_shipments = ConsignmentShipment.objects.select_related("item").order_by("-updated_at")[:20]
    cfg = ShippingSettings.load()
    pins = list(ServiceablePincode.objects.order_by("pincode"))
    return render(
        request,
        "panel/shipping.html",
        {
            "active_nav": "shipping",
            "page_obj": _paginate(request, qs),
            "q": q,
            "seller_shipments": seller_shipments,
            "settings_form": ShippingSettingsPanelForm(instance=cfg),
            "pin_form": PincodePanelForm(),
            "pins": pins,
        },
    )


@staff_required
@require_POST
def shipping_settings_save(request: HttpRequest) -> HttpResponse:
    if not request.user.has_perm("shipping.change_shippingsettings"):
        return _ajax_form_response(False, "Not allowed.", status=403)
    form = ShippingSettingsPanelForm(request.POST, instance=ShippingSettings.load())
    if form.is_valid():
        form.save()
        if _is_ajax(request):
            return _ajax_form_response(True, "Shipping settings saved.")
        messages.success(request, "Shipping settings saved.")
        return redirect("panel:shipping")
    if _is_ajax(request):
        return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    messages.error(request, "Please fix the marked fields.")
    return redirect("panel:shipping")


@staff_required
@require_POST
def pincode_add(request: HttpRequest) -> HttpResponse:
    if not request.user.has_perm("shipping.add_serviceablepincode"):
        return _ajax_form_response(False, "Not allowed.", status=403)
    form = PincodePanelForm(request.POST)
    if form.is_valid():
        form.save()
        if _is_ajax(request):
            return _ajax_form_response(True, "PIN code added.", redirect_url="/panel/shipping/")
        messages.success(request, "PIN code added.")
        return redirect("panel:shipping")
    if _is_ajax(request):
        return _ajax_form_response(False, "Invalid PIN code.", status=400, errors=form.errors)
    messages.error(request, "Invalid PIN code.")
    return redirect("panel:shipping")


@staff_required
@require_POST
def pincode_delete(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("shipping.delete_serviceablepincode"):
        return _ajax_form_response(False, "Not allowed.", status=403)
    get_object_or_404(ServiceablePincode, pk=pk).delete()
    if _is_ajax(request):
        return _ajax_form_response(True, "PIN code deleted.", redirect_url="/panel/shipping/")
    messages.success(request, "PIN code deleted.")
    return redirect("panel:shipping")


@staff_required
def shipment_edit(request: HttpRequest, pk: int) -> HttpResponse:
    shipment = get_object_or_404(OrderShipment.objects.select_related("order"), pk=pk)
    if not request.user.has_perm("shipping.change_ordershipment"):
        return render(request, "panel/403.html", status=403)
    if request.method == "POST":
        old_status = shipment.status
        form = OrderShipmentPanelForm(request.POST, instance=shipment)
        if form.is_valid():
            obj = form.save(commit=False)
            new_status = obj.status
            obj.status = old_status
            obj.save()
            try:
                update_order_shipment_status(obj, new_status, actor=request.user, note="Updated in panel.")
                msg = "Shipment updated."
                if _is_ajax(request):
                    return _ajax_form_response(True, msg, redirect_url="/panel/shipping/")
                messages.success(request, msg)
                return redirect("panel:shipping")
            except ShippingError as exc:
                if _is_ajax(request):
                    return _ajax_form_response(False, str(exc), status=400)
                messages.error(request, str(exc))
        elif _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    else:
        form = OrderShipmentPanelForm(instance=shipment)
    return render(
        request,
        "panel/generic_form.html",
        {"active_nav": "shipping", "title": f"Shipment — {shipment.order.order_number}", "back_url": "/panel/shipping/", "form": form},
    )


@staff_required
@require_POST
def consignment_shipment_receive(request: HttpRequest, pk: int) -> HttpResponse:
    s = get_object_or_404(ConsignmentShipment, pk=pk)
    mark_consignment_received(s)
    if _is_ajax(request):
        return _ajax_form_response(True, "Item marked as Received.", redirect_url="/panel/shipping/")
    messages.success(request, "Item marked as Received.")
    return redirect("panel:shipping")


# ---------------- Consignments ----------------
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
def consignment_review(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(
        ConsignmentItem.objects.select_related("seller", "category", "brand", "linked_product").prefetch_related("photos", "history"),
        pk=pk,
    )
    auth_obj = AuthenticityCheck.objects.filter(item=item).first()
    offer_obj = ValuationOffer.objects.filter(item=item).first()
    earning_obj = SellerEarning.objects.filter(item=item).first()

    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "status":
                transition_item_status(
                    item,
                    request.POST.get("status", ""),
                    actor=request.user,
                    note=request.POST.get("note", ""),
                )
                msg = "Item status updated."
            elif action == "auth":
                af = AuthenticityPanelForm(request.POST, instance=auth_obj)
                if af.is_valid():
                    obj = af.save(commit=False)
                    obj.item = item
                    obj.checked_by = request.user
                    obj.save()
                    msg = "Authenticity check saved."
                else:
                    return _ajax_form_response(False, "Invalid check.", status=400, errors=af.errors)
            elif action == "offer":
                vf = ValuationPanelForm(request.POST, instance=offer_obj)
                if vf.is_valid():
                    obj = vf.save(commit=False)
                    obj.item = item
                    obj.offered_by = request.user
                    obj.save()
                    msg = "Valuation offer saved."
                else:
                    return _ajax_form_response(False, "Invalid offer.", status=400, errors=vf.errors)
            elif action == "list":
                create_catalog_product_from_consignment(item, actor=request.user)
                msg = "Product created in shop."
            elif action == "mark_paid" and earning_obj:
                mark_earning_paid(earning_obj)
                msg = "Earning marked as Paid."
            else:
                msg = "Nothing changed."
            broadcast_admin_dashboard_refresh()
            if _is_ajax(request):
                return _ajax_form_response(True, msg, redirect_url=f"/panel/consignments/{item.pk}/")
            messages.success(request, msg)
            return redirect("panel:consignment_review", pk=item.pk)
        except ConsignmentError as exc:
            if _is_ajax(request):
                return _ajax_form_response(False, str(exc), status=400)
            messages.error(request, str(exc))

    return render(
        request,
        "panel/consignment_review.html",
        {
            "active_nav": "consignments",
            "item": item,
            "auth_form": AuthenticityPanelForm(instance=auth_obj),
            "offer_form": ValuationPanelForm(instance=offer_obj),
            "earning": earning_obj,
            "statuses": ConsignmentItem.Status.choices,
        },
    )


# ---------------- Messages & Chats ----------------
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
    broadcast_admin_dashboard_refresh()
    if _is_ajax(request):
        return _ajax_form_response(True, f"Message {msg.reference_number} updated.")
    messages.success(request, f"Updated message {msg.reference_number}.")
    return redirect("panel:messages")


@staff_required
def chats_list(request: HttpRequest) -> HttpResponse:
    qs = ChatConversation.objects.select_related("user").order_by("-updated_at")
    return render(request, "panel/chats.html", {"active_nav": "chats", "page_obj": _paginate(request, qs)})


# ---------------- Users ----------------
@staff_required
def users_list(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    qs = User.objects.order_by("-date_joined")
    if q:
        qs = qs.filter(Q(email__icontains=q) | Q(first_name__icontains=q) | Q(username__icontains=q))
    return render(request, "panel/users.html", {"active_nav": "users", "page_obj": _paginate(request, qs), "q": q})


@staff_required
def user_edit(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("accounts.change_user"):
        return render(request, "panel/403.html", status=403)
    target = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        form = UserPanelForm(request.POST, instance=target)
        if form.is_valid():
            form.save()
            broadcast_admin_dashboard_refresh()
            if _is_ajax(request):
                return _ajax_form_response(True, "User updated.", redirect_url="/panel/users/")
            messages.success(request, "User updated.")
            return redirect("panel:users")
        if _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    else:
        form = UserPanelForm(instance=target)
    return render(
        request,
        "panel/generic_form.html",
        {"active_nav": "users", "title": f"Edit User — {target.email}", "back_url": "/panel/users/", "form": form},
    )


@staff_required
@require_POST
def user_toggle_block(request: HttpRequest, pk: int) -> HttpResponse:
    if not request.user.has_perm("accounts.change_user"):
        return render(request, "panel/403.html", status=403)
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        if _is_ajax(request):
            return _ajax_form_response(False, "You cannot block yourself.", status=400)
        messages.error(request, "You cannot block yourself.")
        return redirect("panel:users")
    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    msg = f"User {'unblocked' if target.is_active else 'blocked'}."
    if _is_ajax(request):
        return _ajax_form_response(True, msg)
    messages.success(request, msg)
    return redirect("panel:users")


# ---------------- Website Content (fully inside /panel/) ----------------
@staff_required
def content_overview(request: HttpRequest) -> HttpResponse:
    site = SiteSettings.load()
    if request.method == "POST":
        form = SiteSettingsPanelForm(request.POST, request.FILES, instance=site)
        if form.is_valid():
            form.save()
            if _is_ajax(request):
                return _ajax_form_response(True, "Website settings saved.")
            messages.success(request, "Website settings saved.")
            return redirect("panel:content")
        if _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    else:
        form = SiteSettingsPanelForm(instance=site)

    return render(
        request,
        "panel/content.html",
        {
            "active_nav": "content",
            "site_form": form,
            "banners": HomeBanner.objects.order_by("sort_order", "id"),
            "steps": HowItWorksStep.objects.order_by("step_number", "id"),
            "trust_points": TrustPoint.objects.order_by("sort_order", "id"),
            "faqs": FAQ.objects.order_by("sort_order", "id"),
        },
    )


CONTENT_MODEL_MAP = {
    "banner": (HomeBanner, HomeBannerPanelForm, "Home Banner"),
    "step": (HowItWorksStep, StepPanelForm, "How It Works Step"),
    "trust": (TrustPoint, TrustPointPanelForm, "Trust Point"),
    "faq": (FAQ, FAQPanelForm, "FAQ"),
}


@staff_required
def content_item_edit(request: HttpRequest, kind: str, pk: int | None = None) -> HttpResponse:
    if kind not in CONTENT_MODEL_MAP:
        return render(request, "panel/403.html", status=404)
    model_cls, form_cls, label = CONTENT_MODEL_MAP[kind]
    instance = get_object_or_404(model_cls, pk=pk) if pk else None
    if request.method == "POST":
        form = form_cls(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            form.save()
            msg = f"{label} updated." if instance else f"{label} added."
            if _is_ajax(request):
                return _ajax_form_response(True, msg, redirect_url="/panel/content/")
            messages.success(request, msg)
            return redirect("panel:content")
        if _is_ajax(request):
            return _ajax_form_response(False, "Please fix the marked fields.", status=400, errors=form.errors)
    else:
        form = form_cls(instance=instance)
    return render(
        request,
        "panel/generic_form.html",
        {"active_nav": "content", "title": f"{'Edit' if instance else 'Add'} {label}", "back_url": "/panel/content/", "form": form},
    )


@staff_required
@require_POST
def content_item_delete(request: HttpRequest, kind: str, pk: int) -> HttpResponse:
    if kind not in CONTENT_MODEL_MAP:
        return _ajax_form_response(False, "Not found.", status=404)
    model_cls, _, label = CONTENT_MODEL_MAP[kind]
    get_object_or_404(model_cls, pk=pk).delete()
    msg = f"{label} deleted."
    if _is_ajax(request):
        return _ajax_form_response(True, msg, redirect_url="/panel/content/")
    messages.success(request, msg)
    return redirect("panel:content")
