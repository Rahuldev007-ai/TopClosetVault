from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Resale valuation requests and estimates."""
    return coming_soon(request, feature="valuation")
