from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Seller consignment submissions and tracking."""
    return coming_soon(request, feature="consignments")
