from django.urls import path

from . import views

app_name = "shipping"

urlpatterns = [
    path("", views.index, name="index"),
    path("consignment/<int:item_id>/dispatch/", views.seller_dispatch, name="seller_dispatch"),
]
