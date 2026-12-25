from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.product_list, name="index"),
    path("partials/list/", views.product_list_partial, name="list_partial"),
    path("partials/detail/<slug:slug>/", views.product_detail_partial, name="detail_partial"),
    path("<slug:slug>/", views.product_detail, name="detail"),
]
