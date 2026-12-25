from django.urls import path

from . import views

app_name = "panel"

urlpatterns = [
    path("login/", views.panel_login, name="login"),
    path("logout/", views.panel_logout, name="logout"),
    path("", views.dashboard, name="dashboard"),
    # Products & images
    path("products/", views.products_list, name="products"),
    path("products/add/", views.product_edit, name="product_add"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("products/<int:pk>/images/add/", views.product_image_add, name="product_image_add"),
    path("products/images/<int:image_pk>/delete/", views.product_image_delete, name="product_image_delete"),
    # Categories
    path("categories/", views.categories_list, name="categories"),
    path("categories/add/", views.category_edit, name="category_add"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    # Brands
    path("brands/", views.brands_list, name="brands"),
    path("brands/add/", views.brand_edit, name="brand_add"),
    path("brands/<int:pk>/edit/", views.brand_edit, name="brand_edit"),
    path("brands/<int:pk>/delete/", views.brand_delete, name="brand_delete"),
    # Orders & read-only payments
    path("orders/", views.orders_list, name="orders"),
    path("orders/<int:pk>/", views.order_detail_panel, name="order_detail"),
    path("orders/<int:pk>/status/", views.order_status_update, name="order_status"),
    path("payments/", views.payments_list, name="payments"),
    # Shipping
    path("shipping/", views.shipping_list, name="shipping"),
    path("shipping/settings/", views.shipping_settings_save, name="shipping_settings"),
    path("shipping/pincodes/add/", views.pincode_add, name="pincode_add"),
    path("shipping/pincodes/<int:pk>/delete/", views.pincode_delete, name="pincode_delete"),
    path("shipping/orders/<int:pk>/", views.shipment_edit, name="shipment_edit"),
    path("shipping/consignments/<int:pk>/receive/", views.consignment_shipment_receive, name="consignment_receive"),
    # Consignments
    path("consignments/", views.consignments_list, name="consignments"),
    path("consignments/<int:pk>/", views.consignment_review, name="consignment_review"),
    # Messages & chats
    path("messages/", views.messages_list, name="messages"),
    path("messages/<int:pk>/reply/", views.message_reply, name="message_reply"),
    path("chats/", views.chats_list, name="chats"),
    # Users
    path("users/", views.users_list, name="users"),
    path("users/<int:pk>/edit/", views.user_edit, name="user_edit"),
    path("users/<int:pk>/toggle-block/", views.user_toggle_block, name="user_toggle_block"),
    # Website content
    path("content/", views.content_overview, name="content"),
    path("content/<str:kind>/add/", views.content_item_edit, name="content_add"),
    path("content/<str:kind>/<int:pk>/edit/", views.content_item_edit, name="content_edit"),
    path("content/<str:kind>/<int:pk>/delete/", views.content_item_delete, name="content_delete"),
]
