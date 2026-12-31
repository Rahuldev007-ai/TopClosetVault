from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about_page, name="about"),
    path("how-consignment-works/", views.how_it_works_page, name="how_it_works"),
    path("support/", views.support_page, name="support"),
    path("faq/", views.faq_page, name="faq"),
    path("privacy/", views.privacy_policy, name="privacy"),
    path("terms/", views.terms_page, name="terms"),
    path("returns/", views.return_policy, name="returns"),
    path("contact/", views.contact, name="contact"),
    path("my-messages/", views.my_messages, name="my_messages"),
    path("my-messages/partials/list/", views.my_messages_partial, name="my_messages_partial"),
    path("my-messages/<str:ref>/", views.message_detail, name="message_detail"),
    path("my-messages/<str:ref>/partials/detail/", views.message_detail_partial, name="message_detail_partial"),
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
