from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.order_list, name="index"),
    path("partials/list/", views.order_list_partial, name="list_partial"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("success/<str:order_number>/", views.order_success, name="success"),
    path("<str:order_number>/", views.order_detail, name="detail"),
    path("<str:order_number>/partials/detail/", views.order_detail_partial, name="detail_partial"),
    path("<str:order_number>/cancel/", views.order_cancel, name="cancel"),
]
