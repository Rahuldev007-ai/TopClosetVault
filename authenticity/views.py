from django.http import HttpRequest, HttpResponse

from core.views import coming_soon


def index(request: HttpRequest) -> HttpResponse:
    """Multi-point authentication inspection workflows."""
    return coming_soon(request, feature="authenticity")
