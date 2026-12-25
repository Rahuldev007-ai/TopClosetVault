from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

FEATURE_META = {
    "catalog": {
        "eyebrow": "Curated Edit",
        "title": "The Collection",
        "description": "Our curated catalog of authenticated pre-owned handbags, timepieces, ready-to-wear, and footwear is opening soon.",
    },
    "handbags": {
        "eyebrow": "Category Preview",
        "title": "Luxury Handbags",
        "description": "Structured silhouettes, archival classics, and everyday icons—each individually inspected before listing.",
    },
    "watches": {
        "eyebrow": "Category Preview",
        "title": "Watches & Fine Jewelry",
        "description": "Timeless horology and heirloom pieces, prepared with provenance review and careful presentation.",
    },
    "apparel": {
        "eyebrow": "Category Preview",
        "title": "Ready-to-Wear",
        "description": "Tailored outerwear, knitwear, and runway staples selected for craftsmanship, fabric, and condition.",
    },
    "footwear": {
        "eyebrow": "Category Preview",
        "title": "Footwear",
        "description": "From sculptural heels to polished leather flats, every pair is graded transparently before joining the vault.",
    },
    "consignments": {
        "eyebrow": "Seller Concierge",
        "title": "Consign With Us",
        "description": "Submit pieces from your wardrobe for valuation, authentication, photography, and white-glove fulfillment.",
    },
    "authenticity": {
        "eyebrow": "Trust & Verification",
        "title": "Authentication Process",
        "description": "Our multi-point physical and documentation review workflow will be available here in an upcoming release.",
    },
    "valuation": {
        "eyebrow": "Market Guidance",
        "title": "Valuation & Estimates",
        "description": "Request transparent resale estimates based on brand, model, condition, and included accessories.",
    },
    "shipping": {
        "eyebrow": "White-Glove Logistics",
        "title": "Insured Shipping",
        "description": "End-to-end pickup, protective packaging, and tracked delivery details are coming soon.",
    },
    "accounts": {
        "eyebrow": "Member Access",
        "title": "Client Accounts",
        "description": "Sign-in, wishlists, order tracking, and consignment dashboards are arriving in the next milestone.",
    },
    "cart": {
        "eyebrow": "Shopping Bag",
        "title": "Your Bag",
        "description": "Cart and reservation functionality will be introduced alongside the catalog launch.",
    },
    "orders": {
        "eyebrow": "Client Orders",
        "title": "Order History",
        "description": "Track purchases, care documents, and delivery updates from your account once checkout launches.",
    },
}


def home(request: HttpRequest) -> HttpResponse:
    """Render the TopClosetVault landing page."""
    categories = [
        {
            "slug": "handbags",
            "title": "Handbags",
            "subtitle": "Structured icons & archival silhouettes",
            "image": "images/category-handbags.jpg",
            "alt": "Minimalist caramel calfskin leather handbag on a limestone block",
        },
        {
            "slug": "watches",
            "title": "Watches & Jewelry",
            "subtitle": "Enduring craft & refined accents",
            "image": "images/category-watches.jpg",
            "alt": "Classic dress wristwatch with champagne dial and espresso leather strap on ivory linen",
        },
        {
            "slug": "apparel",
            "title": "Ready-to-Wear",
            "subtitle": "Tailored outerwear & quiet staples",
            "image": "images/category-apparel.jpg",
            "alt": "Tailored ivory cashmere trench coat draped on a brushed-brass valet stand",
        },
        {
            "slug": "footwear",
            "title": "Footwear",
            "subtitle": "Architectural heels & leather essentials",
            "image": "images/category-footwear.jpg",
            "alt": "Pair of sculptural black leather slingback heels on travertine stone",
        },
    ]

    steps = [
        {
            "number": "01",
            "title": "Submit & Evaluate",
            "description": "Share details and clear photographs of your piece. Our team prepares a transparent valuation range.",
        },
        {
            "number": "02",
            "title": "Authenticate & Prepare",
            "description": "Items undergo a detailed inspection of materials, hardware, stitching, and provenance records.",
        },
        {
            "number": "03",
            "title": "List & Dispatch",
            "description": "Once approved, your piece is presented in the vault and dispatched with careful protective packaging.",
        },
    ]

    pillars = [
        {
            "title": "Multi-Point Inspection",
            "description": "Hardware, stitching, serial conventions, lining, and finish are reviewed systematically before listing.",
        },
        {
            "title": "Honest Condition Grading",
            "description": "Every mark, patina, or missing accessory is documented plainly so buyers know exactly what arrives.",
        },
        {
            "title": "Traceable Handling",
            "description": "From initial submission to final delivery, each piece is tracked with care through dedicated workflows.",
        },
    ]

    context = {
        "categories": categories,
        "steps": steps,
        "pillars": pillars,
    }
    return render(request, "core/home.html", context)


def coming_soon(request: HttpRequest, feature: str = "catalog") -> HttpResponse:
    """Render a polished coming-soon page for unbuilt Week 1 routes."""
    meta = FEATURE_META.get(
        feature,
        {
            "eyebrow": "Upcoming Release",
            "title": "Coming Soon",
            "description": "This section of TopClosetVault is currently in development and will be available in an upcoming release.",
        },
    )
    return render(request, "core/coming_soon.html", {"feature": meta})


def custom_404(request: HttpRequest, exception) -> HttpResponse:
    """Render the custom 404 Not Found page."""
    return render(request, "404.html", status=404)


def custom_500(request: HttpRequest) -> HttpResponse:
    """Render the custom 500 Server Error page."""
    return render(request, "500.html", status=500)
