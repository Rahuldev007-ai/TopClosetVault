from django.urls import path

from . import views

app_name = "authenticity"

urlpatterns = [
    path("", views.index, name="index"),
]
