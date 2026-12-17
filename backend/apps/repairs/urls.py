from django.urls import path

from . import views
from .estimates import RepairEstimateView
from .nearby import NearbyStoresView
from .slots import AvailableRepairSlotsView, BookRepairView, PublishRepairSlotView


urlpatterns = [
    path("partner/stores/", views.StoreRegister.as_view()),
    path("stores/nearby/", NearbyStoresView.as_view()),
    path("stores/<uuid:pk>/slots/", AvailableRepairSlotsView.as_view()),
    path(
        "partner/stores/<uuid:pk>/slots/",
        PublishRepairSlotView.as_view(),
    ),
    path("admin/stores/verify/", views.AdminStoreVerify.as_view()),
    path("repairs/", views.MyRepairs.as_view()),
    path("repairs/estimate/", RepairEstimateView.as_view()),
    path("repairs/book/", BookRepairView.as_view()),
    path("repairs/<uuid:pk>/quote/", views.QuoteDecision.as_view()),
    path("partner/repairs/", views.PartnerRepairs.as_view()),
    path("partner/repairs/<uuid:pk>/", views.PartnerRepairUpdate.as_view()),
    path("admin/repairs/", views.AdminRepairs.as_view()),
]
