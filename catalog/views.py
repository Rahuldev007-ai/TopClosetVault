"""Catalog views: product list with search/filters/sorting/pagination and product details."""
from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from .models import Brand, Category, Product

SORT_OPTIONS = {
    "newest": ("Newest first", "-created_at"),
    "price_low": ("Price: Low to High", "price"),
    "price_high": ("Price: High to Low", "-price"),
    "name_az": ("Name: A to Z", "name"),
}

ALLOWED_STATUS_FILTERS = {
    Product.Status.AVAILABLE,
    Product.Status.RESERVED,
    Product.Status.SOLD,
}


def _parse_decimal(value: str | None):
    if not value:
        return None
    try:
        parsed = Decimal(value.strip())
        return parsed if parsed >= 0 else None
    except (InvalidOperation, ValueError):
        return None


def _build_catalog_context(request: HttpRequest) -> dict:
    queryset = (
        Product.objects.public()
        .select_related("category", "brand")
        .prefetch_related("images")
    )

    q = (request.GET.get("q") or "").strip()
    category_slug = (request.GET.get("category") or "").strip()
    brand_slug = (request.GET.get("brand") or "").strip()
    condition = (request.GET.get("condition") or "").strip()
    status = (request.GET.get("status") or "").strip()
    min_price_raw = (request.GET.get("min_price") or "").strip()
    max_price_raw = (request.GET.get("max_price") or "").strip()
    sort_key = (request.GET.get("sort") or "newest").strip()

    if q:
        queryset = queryset.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(brand__name__icontains=q)
            | Q(category__name__icontains=q)
        )

    if category_slug:
        queryset = queryset.filter(category__slug=category_slug)

    if brand_slug:
        queryset = queryset.filter(brand__slug=brand_slug)

    valid_conditions = {choice[0] for choice in Product.Condition.choices}
    if condition in valid_conditions:
        queryset = queryset.filter(condition=condition)

    if status in ALLOWED_STATUS_FILTERS:
        queryset = queryset.filter(status=status)

    min_price = _parse_decimal(min_price_raw)
    if min_price is not None:
        queryset = queryset.filter(price__gte=min_price)

    max_price = _parse_decimal(max_price_raw)
    if max_price is not None:
        queryset = queryset.filter(price__lte=max_price)

    if sort_key not in SORT_OPTIONS:
        sort_key = "newest"
    queryset = queryset.order_by(SORT_OPTIONS[sort_key][1], "-id")

    paginator = Paginator(queryset, 8)
    page_number = request.GET.get("page") or 1
    page_obj = paginator.get_page(page_number)

    # Preserve filter query params for pagination links.
    query_params = request.GET.copy()
    query_params.pop("page", None)

    return {
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "total_count": paginator.count,
        "categories": Category.objects.filter(is_active=True).order_by("sort_order", "name"),
        "brands": Brand.objects.filter(is_active=True).order_by("name"),
        "conditions": Product.Condition.choices,
        "statuses": [
            (Product.Status.AVAILABLE, "Available"),
            (Product.Status.RESERVED, "Reserved"),
            (Product.Status.SOLD, "Sold"),
        ],
        "sort_options": [(k, v[0]) for k, v in SORT_OPTIONS.items()],
        "filters": {
            "q": q,
            "category": category_slug,
            "brand": brand_slug,
            "condition": condition,
            "status": status,
            "min_price": min_price_raw,
            "max_price": max_price_raw,
            "sort": sort_key,
        },
        "query_string": query_params.urlencode(),
    }


def product_list(request: HttpRequest) -> HttpResponse:
    """Render the full product list page."""
    return render(request, "catalog/product_list.html", _build_catalog_context(request))


def product_list_partial(request: HttpRequest) -> HttpResponse:
    """Return product grid partial for live WebSocket refresh."""
    return render(request, "catalog/partials/product_grid.html", _build_catalog_context(request))


def _build_detail_context(slug: str, user=None) -> dict:
    product = get_object_or_404(
        Product.objects.public().select_related("category", "brand").prefetch_related("images"),
        slug=slug,
    )
    images = list(product.images.all())
    similar_products = list(
        Product.objects.public()
        .filter(category=product.category)
        .exclude(pk=product.pk)
        .select_related("category", "brand")
        .prefetch_related("images")[:4]
    )
    in_wishlist = False
    if user and user.is_authenticated:
        from accounts.models import WishlistItem

        in_wishlist = WishlistItem.objects.filter(user=user, product=product).exists()
    return {
        "product": product,
        "images": images,
        "similar_products": similar_products,
        "in_wishlist": in_wishlist,
    }


def product_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """Render a single product page. Draft products always return 404."""
    return render(request, "catalog/product_detail.html", _build_detail_context(slug, request.user))


def product_detail_partial(request: HttpRequest, slug: str) -> HttpResponse:
    """Return product detail body partial for live WebSocket refresh."""
    try:
        context = _build_detail_context(slug, request.user)
    except Http404:
        return render(request, "catalog/partials/product_unavailable.html", status=404)
    return render(request, "catalog/partials/product_detail_body.html", context)
