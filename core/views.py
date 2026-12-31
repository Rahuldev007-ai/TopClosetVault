import hashlib
import time

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from catalog.models import Category, Product

from .forms import ContactForm
from .models import FAQ, HomeBanner, HowItWorksStep, TrustPoint

CONTACT_COOLDOWN_SECONDS = 30

FEATURE_META = {
    "consignments": {
        "eyebrow": "Coming Soon",
        "title": "Sell With Us",
        "description": "Our online selling form is coming soon. For now, please send us a message on the Contact page.",
    },
    "authenticity": {
        "eyebrow": "Coming Soon",
        "title": "How We Check Items",
        "description": "Our full inspection guide is coming soon. Every item is checked carefully before it is shown on the site.",
    },
    "valuation": {
        "eyebrow": "Coming Soon",
        "title": "Price Check",
        "description": "Our price estimate tool is coming soon. You can ask us about an item using the Contact page.",
    },
    "shipping": {
        "eyebrow": "Coming Soon",
        "title": "Delivery Info",
        "description": "Full delivery and tracking details are coming soon. Please contact us if you have a delivery question.",
    },
    "accounts": {
        "eyebrow": "Coming Soon",
        "title": "My Account",
        "description": "Customer sign-in and wishlists are coming soon.",
    },
    "cart": {
        "eyebrow": "Coming Soon",
        "title": "Shopping Bag",
        "description": "The shopping bag and checkout are coming soon. You can browse all items in the shop now.",
    },
    "orders": {
        "eyebrow": "Coming Soon",
        "title": "My Orders",
        "description": "Order tracking will be ready once checkout opens.",
    },
}


def _home_context() -> dict:
    banners = list(HomeBanner.objects.filter(is_active=True).order_by("sort_order", "id"))
    categories = list(Category.objects.filter(is_active=True).order_by("sort_order", "name"))
    featured_products = list(
        Product.objects.public()
        .filter(is_featured=True)
        .select_related("category", "brand")
        .prefetch_related("images")[:8]
    )
    steps = list(HowItWorksStep.objects.filter(is_active=True).order_by("step_number", "id"))
    trust_points = list(TrustPoint.objects.filter(is_active=True).order_by("sort_order", "id"))
    faqs = list(FAQ.objects.filter(is_active=True).order_by("sort_order", "id"))

    return {
        "banners": banners,
        "categories": categories,
        "featured_products": featured_products,
        "steps": steps,
        "trust_points": trust_points,
        "faqs": faqs,
    }


def home(request: HttpRequest) -> HttpResponse:
    """Render the database-driven home page."""
    return render(request, "core/home.html", _home_context())


def home_partial(request: HttpRequest) -> HttpResponse:
    """Return the home page main sections for live WebSocket refresh."""
    return render(request, "core/partials/home_content.html", _home_context())


def header_partial(request: HttpRequest) -> HttpResponse:
    """Return the navbar markup for live WebSocket refresh."""
    return render(request, "partials/navbar.html")


def footer_partial(request: HttpRequest) -> HttpResponse:
    """Return the footer markup for live WebSocket refresh."""
    return render(request, "partials/footer.html")


def contact(request: HttpRequest) -> HttpResponse:
    """Contact form with validation, spam trap, and duplicate submission guard."""
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            now = time.time()
            fingerprint_raw = (
                f"{form.cleaned_data['email'].lower()}|"
                f"{form.cleaned_data['subject'].strip().lower()}|"
                f"{form.cleaned_data['message'].strip().lower()}"
            )
            fingerprint = hashlib.sha256(fingerprint_raw.encode("utf-8")).hexdigest()

            last_sent_at = request.session.get("contact_last_sent_at", 0)
            last_fingerprint = request.session.get("contact_last_fingerprint", "")

            if last_fingerprint == fingerprint and (now - last_sent_at) < 300:
                messages.warning(
                    request,
                    "You already sent this message. Please wait before sending it again.",
                )
                return redirect("core:contact")

            if (now - last_sent_at) < CONTACT_COOLDOWN_SECONDS:
                wait_seconds = int(CONTACT_COOLDOWN_SECONDS - (now - last_sent_at)) + 1
                messages.warning(
                    request,
                    f"Please wait {wait_seconds} seconds before sending another message.",
                )
                return render(request, "core/contact.html", {"form": form}, status=429)

            saved_msg = form.save(commit=False)
            # Only link to the user's account when logged in (never link by email alone).
            if request.user.is_authenticated:
                saved_msg.user = request.user
            saved_msg.save()
            request.session["contact_last_sent_at"] = now
            request.session["contact_last_fingerprint"] = fingerprint
            messages.success(
                request,
                f"Thank you! Your message has been sent. Reference number: {saved_msg.reference_number}",
            )
            return redirect("core:contact")
        else:
            messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = ContactForm()

    return render(request, "core/contact.html", {"form": form})


def coming_soon(request: HttpRequest, feature: str = "catalog") -> HttpResponse:
    """Render a simple coming-soon page for future features."""
    meta = FEATURE_META.get(
        feature,
        {
            "eyebrow": "Coming Soon",
            "title": "This Page Is Coming Soon",
            "description": "We are still building this section. Please check back soon or visit our shop.",
        },
    )
    return render(request, "core/coming_soon.html", {"feature": meta})


def custom_404(request: HttpRequest, exception) -> HttpResponse:
    """Render the custom 404 Not Found page."""
    return render(request, "404.html", status=404)


def custom_500(request: HttpRequest) -> HttpResponse:
    """Render the custom 500 Server Error page."""
    return render(request, "500.html", status=500)


def about_page(request: HttpRequest) -> HttpResponse:
    return render(request, "core/about.html")


def how_it_works_page(request: HttpRequest) -> HttpResponse:
    """Public guide explaining how consignment, manual checks, and offers work."""
    steps = list(HowItWorksStep.objects.filter(is_active=True).order_by("step_number", "id"))
    trust_points = list(TrustPoint.objects.filter(is_active=True).order_by("sort_order", "id"))
    return render(
        request,
        "core/how_consignment_works.html",
        {"steps": steps, "trust_points": trust_points},
    )


def support_page(request: HttpRequest) -> HttpResponse:
    """Customer support hub linking to contact, chat, FAQs, orders, and policies."""
    faqs = list(FAQ.objects.filter(is_active=True).order_by("sort_order", "id")[:6])
    return render(request, "core/support.html", {"faqs": faqs})


def faq_page(request: HttpRequest) -> HttpResponse:
    faqs = list(FAQ.objects.filter(is_active=True).order_by("sort_order", "id"))
    return render(request, "core/faq.html", {"faqs": faqs})


def privacy_policy(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "core/policy.html",
        {
            "title": "Privacy Policy",
            "sections": [
                ("What We Collect", "We collect your name, email, optional mobile number, saved addresses, and messages you send us."),
                ("How We Use It", "We use this information only to manage your account, orders, consignments, and support replies."),
                ("Private Files", "Purchase bills and chat messages are private and visible only to you and authorized staff."),
            ],
        },
    )


def terms_page(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "core/policy.html",
        {
            "title": "Terms & Conditions",
            "sections": [
                ("Pre-Owned Items", "Every item is a single pre-owned piece, so quantity is always 1."),
                ("Pricing & Payments", "All prices and shipping charges are calculated on the server. Online payments currently run in Razorpay Test Mode."),
                ("Consignment Checks", "All authenticity checks and valuation offers are completed manually by staff."),
            ],
        },
    )


def return_policy(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "core/policy.html",
        {
            "title": "Return Policy",
            "sections": [
                ("Cancelling an Order", "You can cancel an order anytime before it is shipped."),
                ("Refunds", "Paid online orders that qualify for a refund are refunded once through Razorpay Test Mode."),
                ("Seller Returns", "Rejected or withdrawn consignment items are returned to the seller with tracked shipping details."),
            ],
        },
    )


from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.auth.decorators import login_required  # noqa: E402
from django.db.models import Count, Sum  # noqa: E402
from django.db.models.functions import TruncDate  # noqa: E402
from django.http import JsonResponse  # noqa: E402
from django.shortcuts import get_object_or_404  # noqa: E402
from django.utils import timezone  # noqa: E402
from datetime import timedelta  # noqa: E402

from .models import ChatConversation, ChatMessage  # noqa: E402
from .realtime import broadcast_chat_message  # noqa: E402


@login_required
def chat_list(request: HttpRequest) -> HttpResponse:
    conversations = list(
        ChatConversation.objects.filter(user=request.user).prefetch_related("messages")
    )
    return render(request, "core/chat_list.html", {"conversations": conversations})


@login_required
def chat_create(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        subject = (request.POST.get("subject") or "").strip() or "General help"
        text = (request.POST.get("message") or "").strip()
        if len(text) < 2:
            messages.error(request, "Please type a short message to start your chat.")
            return redirect("core:chat_list")
        conv = ChatConversation.objects.create(user=request.user, subject=subject[:160])
        ChatMessage.objects.create(
            conversation=conv,
            sender=request.user,
            text=text[:2000],
            is_staff_reply=False,
        )
        messages.success(request, "Chat started! Our team will reply here.")
        return redirect("core:chat_detail", pk=conv.pk)
    return redirect("core:chat_list")


@login_required
def chat_detail(request: HttpRequest, pk: int) -> HttpResponse:
    conv = get_object_or_404(ChatConversation, pk=pk)
    if conv.user_id != request.user.id and not request.user.is_staff:
        return HttpResponse("Not allowed.", status=403)

    if request.method == "POST" and conv.status == ChatConversation.Status.OPEN:
        text = (request.POST.get("message") or "").strip()
        if text:
            msg = ChatMessage.objects.create(
                conversation=conv,
                sender=request.user,
                text=text[:2000],
                is_staff_reply=request.user.is_staff,
            )
            conv.save(update_fields=["updated_at"])
            broadcast_chat_message(
                conv.pk,
                {
                    "event": "chat_message",
                    "id": msg.pk,
                    "sender": "Staff" if msg.is_staff_reply else request.user.display_name,
                    "is_staff_reply": msg.is_staff_reply,
                    "text": msg.text,
                    "created_at": msg.created_at.strftime("%d %b, %I:%M %p"),
                },
            )
        return redirect("core:chat_detail", pk=conv.pk)

    # Mark incoming messages as read.
    if request.user.is_staff:
        conv.messages.filter(is_staff_reply=False, is_read=False).update(is_read=True)
    else:
        conv.messages.filter(is_staff_reply=True, is_read=False).update(is_read=True)

    return render(
        request,
        "core/chat_detail.html",
        {"conversation": conv, "chat_messages": list(conv.messages.all())},
    )


def admin_dashboard_stats(request: HttpRequest) -> HttpResponse:
    """Staff-only JSON endpoint powering live Chart.js admin dashboard graphs."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Staff access only."}, status=403)

    from orders.models import Order

    try:
        days = int(request.GET.get("days", 30))
    except (TypeError, ValueError):
        days = 30
    days = max(1, min(days, 365))
    since = timezone.now() - timedelta(days=days)

    UserModel = get_user_model()
    paid_orders = Order.objects.filter(
        payment_status=Order.PaymentStatus.PAID,
        created_at__gte=since,
    ).exclude(status=Order.Status.CANCELLED)

    revenue = float(paid_orders.aggregate(total=Sum("total_amount"))["total"] or 0)

    sales_by_day = list(
        paid_orders.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Sum("total_amount"))
        .order_by("day")
    )
    orders_by_status = list(
        Order.objects.filter(created_at__gte=since)
        .values("status")
        .annotate(count=Count("id"))
        .order_by("status")
    )
    products_by_category = list(
        Product.objects.values("category__name")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    payment_methods = list(
        Order.objects.filter(created_at__gte=since)
        .values("payment_method")
        .annotate(count=Count("id"))
        .order_by("payment_method")
    )
    new_users = list(
        UserModel.objects.filter(date_joined__gte=since)
        .annotate(day=TruncDate("date_joined"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )

    from .models import ContactMessage

    unread_contact = ContactMessage.objects.filter(is_read=False).count()
    unread_chat = ChatMessage.objects.filter(is_staff_reply=False, is_read=False).count()

    return JsonResponse(
        {
            "cards": {
                "users": UserModel.objects.count(),
                "products": Product.objects.count(),
                "orders": Order.objects.count(),
                "revenue": round(revenue, 2),
                "unread_messages": unread_contact + unread_chat,
            },
            "sales_by_day": {
                "labels": [str(r["day"]) for r in sales_by_day],
                "values": [float(r["total"] or 0) for r in sales_by_day],
            },
            "orders_by_status": {
                "labels": [r["status"].title() for r in orders_by_status],
                "values": [r["count"] for r in orders_by_status],
            },
            "products_by_category": {
                "labels": [r["category__name"] or "Uncategorized" for r in products_by_category],
                "values": [r["count"] for r in products_by_category],
            },
            "payment_methods": {
                "labels": [r["payment_method"].upper() for r in payment_methods],
                "values": [r["count"] for r in payment_methods],
            },
            "new_users": {
                "labels": [str(r["day"]) for r in new_users],
                "values": [r["count"] for r in new_users],
            },
        }
    )


@login_required
def my_messages(request: HttpRequest) -> HttpResponse:
    from .models import ContactMessage

    items = list(ContactMessage.objects.filter(user=request.user).prefetch_related("history"))
    return render(request, "core/my_messages.html", {"items": items})


@login_required
def my_messages_partial(request: HttpRequest) -> HttpResponse:
    from .models import ContactMessage

    items = list(ContactMessage.objects.filter(user=request.user).prefetch_related("history"))
    return render(request, "core/partials/my_messages_list.html", {"items": items})


@login_required
def message_detail(request: HttpRequest, ref: str) -> HttpResponse:
    from .models import ContactMessage

    msg = get_object_or_404(
        ContactMessage.objects.prefetch_related("history__changed_by"),
        reference_number=ref,
        user=request.user,
    )
    return render(request, "core/message_detail.html", {"msg": msg})


@login_required
def message_detail_partial(request: HttpRequest, ref: str) -> HttpResponse:
    from .models import ContactMessage

    msg = get_object_or_404(
        ContactMessage.objects.prefetch_related("history__changed_by"),
        reference_number=ref,
        user=request.user,
    )
    return render(request, "core/partials/message_detail_body.html", {"msg": msg})
