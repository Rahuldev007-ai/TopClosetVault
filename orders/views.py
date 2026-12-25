from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Checkout, orders, and purchase history."""
    return coming_soon(request, feature="orders")
