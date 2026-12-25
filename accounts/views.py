from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Placeholder landing route for client accounts."""
    return coming_soon(request, feature="accounts")
