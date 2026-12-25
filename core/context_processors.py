"""Template context processor exposing live site settings and navigation."""
from catalog.models import Category

from .models import SiteSettings


def site_context(request):
    """Provide website settings and menu categories on every page."""
    try:
        site_settings = SiteSettings.load()
    except Exception:
        site_settings = None

    try:
        footer_categories = list(
            Category.objects.filter(is_active=True, show_in_menu=True).order_by("sort_order", "name")[:6]
        )
    except Exception:
        footer_categories = []

    return {
        "site_settings": site_settings,
        "footer_categories": footer_categories,
    }
