from django.urls import path

from . import views

app_name = "consignments"

urlpatterns = [
    path("", views.my_items, name="index"),
    path("partials/list/", views.my_items_partial, name="list_partial"),
    path("new/", views.item_create, name="create"),
    path("<int:pk>/", views.item_detail, name="detail"),
    path("<int:pk>/partials/detail/", views.item_detail_partial, name="detail_partial"),
    path("<int:pk>/edit/", views.item_edit, name="edit"),
    path("<int:pk>/submit/", views.item_submit, name="submit"),
    path("<int:pk>/accept/", views.item_accept_offer, name="accept_offer"),
    path("<int:pk>/reject/", views.item_reject_offer, name="reject_offer"),
    path("<int:pk>/withdraw/", views.item_withdraw, name="withdraw"),
    path("<int:pk>/bill/", views.private_bill_view, name="bill"),
]
