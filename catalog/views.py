from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Curated catalog browsing and product detail views."""
    return coming_soon(request, feature="catalog")
