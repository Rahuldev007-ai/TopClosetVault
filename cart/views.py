from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Shopping bag and item reservation workflows."""
    return coming_soon(request, feature="cart")
