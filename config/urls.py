"""
URL configuration for TopClosetVault project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "TopClosetVault Administration"
admin.site.site_title = "TopClosetVault Admin"
admin.site.index_title = "Platform Management"

urlpatterns = [
    path("admin/", admin.site.urls),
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
