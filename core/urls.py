from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about_page, name="about"),
    path("faq/", views.faq_page, name="faq"),
    path("privacy/", views.privacy_policy, name="privacy"),
    path("terms/", views.terms_page, name="terms"),
    path("returns/", views.return_policy, name="returns"),
    path("contact/", views.contact, name="contact"),
    path("chat/", views.chat_list, name="chat_list"),
    path("chat/new/", views.chat_create, name="chat_create"),
    path("chat/<int:pk>/", views.chat_detail, name="chat_detail"),
    path("admin-api/dashboard-stats/", views.admin_dashboard_stats, name="admin_dashboard_stats"),
    path("coming-soon/<slug:feature>/", views.coming_soon, name="coming_soon"),
    # Live update HTML partial endpoints (public, safe content only).
    path("partials/home/", views.home_partial, name="home_partial"),
    path("partials/header/", views.header_partial, name="header_partial"),
    path("partials/footer/", views.footer_partial, name="footer_partial"),
]
