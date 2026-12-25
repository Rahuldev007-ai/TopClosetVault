from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.order_list, name="index"),
    path("partials/list/", views.order_list_partial, name="list_partial"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("webhooks/razorpay/", views.razorpay_webhook, name="razorpay_webhook"),
    path("success/<str:order_number>/", views.order_success, name="success"),
    path("<str:order_number>/pay/", views.pay_order, name="pay"),
    path("<str:order_number>/verify/", views.verify_payment, name="verify_payment"),
    path("<str:order_number>/payment-failed/", views.payment_failed, name="payment_failed"),
    path("<str:order_number>/payment-pending/", views.payment_pending, name="payment_pending"),
    path("<str:order_number>/", views.order_detail, name="detail"),
    path("<str:order_number>/partials/detail/", views.order_detail_partial, name="detail_partial"),
    path("<str:order_number>/cancel/", views.order_cancel, name="cancel"),
]
