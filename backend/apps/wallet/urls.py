# Mounted by config/urls.py as:  path("api/wallet/", include("apps.wallet.urls"))
from django.urls import path

from . import views

urlpatterns = [
    path("summary/", views.WalletSummaryView.as_view(), name="wallet-summary"),
    path("transactions/", views.WalletTransactionListView.as_view(), name="wallet-transactions"),
    path("disputes/", views.DisputeView.as_view(), name="wallet-disputes"),
]
