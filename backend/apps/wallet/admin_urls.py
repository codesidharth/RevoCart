# Mounted by config/urls.py as:  path("api/admin/", include("apps.wallet.admin_urls"))
# Gives: /api/admin/escrow/, /api/admin/escrow/release/, /api/admin/disputes/
from django.urls import path

from . import views

urlpatterns = [
    path("escrow/", views.AdminEscrowListView.as_view(), name="admin-escrow-list"),
    path("escrow/release/", views.AdminEscrowReleaseView.as_view(), name="admin-escrow-release"),
    path("disputes/", views.AdminDisputeListView.as_view(), name="admin-dispute-list"),
]
