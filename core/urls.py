from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("coming-soon/<slug:feature>/", views.coming_soon, name="coming_soon"),
]
