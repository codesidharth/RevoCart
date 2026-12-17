from django.urls import path

from . import views
from .chat import NegotiationMessagesView
from .meetups import MeetupStoresView


urlpatterns = [
    path("listings/", views.ListingList.as_view()),
    path("listings/create/", views.ListingCreate.as_view()),
    path("listings/<uuid:pk>/", views.ListingDetail.as_view()),
    path("listings/<uuid:pk>/delist/", views.ListingDelist.as_view()),
    path("negotiations/", views.MyNegotiations.as_view()),
    path("negotiations/bid/", views.Bid.as_view()),
    path("negotiations/<uuid:pk>/", views.NegotiationDetail.as_view()),
    path(
        "negotiations/<uuid:pk>/accept/",
        views.Respond.as_view(accept=True),
    ),
    path(
        "negotiations/<uuid:pk>/reject/",
        views.Respond.as_view(accept=False),
    ),
    path(
        "negotiations/<uuid:pk>/messages/",
        NegotiationMessagesView.as_view(),
    ),
    path(
        "negotiations/<uuid:pk>/meetup-stores/",
        MeetupStoresView.as_view(),
    ),
]
