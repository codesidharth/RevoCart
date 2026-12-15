from django.urls import path

from . import views

urlpatterns = [
    path("queue/", views.AdminKYCQueueView.as_view()),
]
