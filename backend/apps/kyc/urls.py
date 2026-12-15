from django.urls import path

from . import views

urlpatterns = [
    path("submit/", views.KYCSubmitView.as_view()),
    path("status/", views.KYCStatusView.as_view()),
]
