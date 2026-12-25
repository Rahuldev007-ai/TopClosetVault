from django.urls import path

from . import views

app_name = "cart"

urlpatterns = [
    path("", views.cart_view, name="index"),
    path("partials/body/", views.cart_partial, name="partial"),
    path("add/<int:product_id>/", views.cart_add, name="add"),
    path("remove/<int:product_id>/", views.cart_remove, name="remove"),
    path("move-to-wishlist/<int:product_id>/", views.cart_move_to_wishlist, name="move_to_wishlist"),
]
