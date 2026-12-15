from django.urls import path

from . import views

urlpatterns = [
    path("export/", views.ReportExportView.as_view()),
    path("csv/", views.ReportExportView.as_view()),  # alias: the spec doc uses this name
    path("audit-logs/", views.AuditLogListView.as_view()),
    path("<uuid:export_id>/", views.ReportStatusView.as_view()),
]
