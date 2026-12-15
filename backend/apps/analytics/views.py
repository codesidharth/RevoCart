from django.db import transaction
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.permissions import IsStaffSuperuser

from .models import AdminAuditLog, ReportExport
from .tasks import generate_csv_report
from .utils import log_admin_action


class ExportRequestSerializer(serializers.Serializer):
    report_type = serializers.ChoiceField(choices=ReportExport.ReportType.choices)


def _export_payload(export, request):
    return {
        "id": str(export.id),
        "report_type": export.report_type,
        "status": export.status,
        "download_url": request.build_absolute_uri(export.file.url) if export.file else None,
        "error": export.error,
    }


class ReportExportView(APIView):
    """POST /api/admin/reports/export/  {report_type} -> queues a Celery job."""

    permission_classes = [IsStaffSuperuser]

    def post(self, request):
        ser = ExportRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        export = ReportExport.objects.create(requested_by=request.user, report_type=ser.validated_data["report_type"])
        log_admin_action(request, "REPORT_EXPORT", "ReportExport", export.id, {"type": export.report_type})
        transaction.on_commit(lambda: generate_csv_report.delay(str(export.id)))
        return Response(_export_payload(export, request), status=status.HTTP_202_ACCEPTED)


class ReportStatusView(APIView):
    """GET /api/admin/reports/<id>/ -> poll until status == DONE, then use download_url."""

    permission_classes = [IsStaffSuperuser]

    def get(self, request, export_id):
        export = ReportExport.objects.filter(id=export_id).first()
        if not export:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(_export_payload(export, request))


class AuditLogListView(APIView):
    """GET /api/admin/reports/audit-logs/ -> latest 200 entries for the /admin viewer."""

    permission_classes = [IsStaffSuperuser]

    def get(self, request):
        rows = AdminAuditLog.objects.select_related("actor")[:200]
        return Response([
            {
                "id": str(a.id),
                "created_at": a.created_at,
                "actor": a.actor.email if a.actor else None,
                "action": a.action,
                "target_type": a.target_type,
                "target_id": a.target_id,
                "diff": a.diff,
                "ip_address": a.ip_address,
            }
            for a in rows
        ])
