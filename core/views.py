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

            form.save()
            request.session["contact_last_sent_at"] = now
            request.session["contact_last_fingerprint"] = fingerprint
            messages.success(
                request,
                "Thank you! Your message has been sent. We will reply soon.",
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
