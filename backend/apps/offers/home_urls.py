# Mounted by config/urls.py as:  path("api/home/", include("apps.offers.home_urls"))
from django.urls import path

from . import views

urlpatterns = [
    path("layout/", views.HomeLayoutView.as_view(), name="home-layout"),
]
