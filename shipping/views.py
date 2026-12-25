from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Insured pickup, packaging, and delivery tracking."""
    return coming_soon(request, feature="shipping")
