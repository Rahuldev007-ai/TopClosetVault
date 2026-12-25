from django.urls import path

from . import views

app_name = "panel"

urlpatterns = [
    path("login/", views.panel_login, name="login"),
    path("logout/", views.panel_logout, name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("products/", views.products_list, name="products"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("categories/", views.categories_list, name="categories"),
    path("brands/", views.brands_list, name="brands"),
    path("orders/", views.orders_list, name="orders"),
    path("orders/<int:pk>/status/", views.order_status_update, name="order_status"),
    path("payments/", views.payments_list, name="payments"),
    path("shipping/", views.shipping_list, name="shipping"),
    path("consignments/", views.consignments_list, name="consignments"),
    path("messages/", views.messages_list, name="messages"),
    path("messages/<int:pk>/reply/", views.message_reply, name="message_reply"),
    path("chats/", views.chats_list, name="chats"),
    path("users/", views.users_list, name="users"),
    path("users/<int:pk>/toggle-block/", views.user_toggle_block, name="user_toggle_block"),
    path("content/", views.content_overview, name="content"),
]
