"""
URL configuration for TopClosetVault project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "TopClosetVault Admin"
admin.site.site_title = "TopClosetVault Admin"
admin.site.index_title = "Manage your website"

# Add live product status counts and unread message count to the admin home page.
_original_admin_index = admin.site.index


def _custom_admin_index(request, extra_context=None):
    from catalog.models import Product
    from core.models import ContactMessage

    extra_context = dict(extra_context or {})
    extra_context["tcv_stats"] = {
        "draft": Product.objects.filter(status=Product.Status.DRAFT).count(),
        "available": Product.objects.filter(status=Product.Status.AVAILABLE).count(),
        "reserved": Product.objects.filter(status=Product.Status.RESERVED).count(),
        "sold": Product.objects.filter(status=Product.Status.SOLD).count(),
        "unread_messages": ContactMessage.objects.filter(is_read=False).count(),
    }
    return _original_admin_index(request, extra_context=extra_context)


admin.site.index = _custom_admin_index

urlpatterns = [
    path("admin/", admin.site.urls),
    path("panel/", include("panel.urls", namespace="panel")),
    path("", include("core.urls", namespace="core")),
    path("accounts/", include("accounts.urls", namespace="accounts")),
    path("catalog/", include("catalog.urls", namespace="catalog")),
    path("cart/", include("cart.urls", namespace="cart")),
    path("orders/", include("orders.urls", namespace="orders")),
    path("consignments/", include("consignments.urls", namespace="consignments")),
    path("authenticity/", include("authenticity.urls", namespace="authenticity")),
    path("valuation/", include("valuation.urls", namespace="valuation")),
    path("shipping/", include("shipping.urls", namespace="shipping")),
]

# Serve media files through Django only during local development (DEBUG=True).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "core.views.custom_404"
handler500 = "core.views.custom_500"
