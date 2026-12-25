from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("contact/", views.contact, name="contact"),
    path("coming-soon/<slug:feature>/", views.coming_soon, name="coming_soon"),
    # Live update HTML partial endpoints (public, safe content only).
    path("partials/home/", views.home_partial, name="home_partial"),
    path("partials/header/", views.header_partial, name="header_partial"),
    path("partials/footer/", views.footer_partial, name="footer_partial"),
]
