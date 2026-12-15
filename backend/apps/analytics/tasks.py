import csv
import io

from celery import shared_task
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile

from .models import AdminAuditLog, ReportExport


def _rows(report_type):
    if report_type == ReportExport.ReportType.USERS:
        User = get_user_model()
        yield ["id", "email", "full_name", "role", "is_active", "date_joined"]
        for u in User.objects.all().iterator():
            yield [u.id, u.email, u.full_name, u.role, u.is_active, u.date_joined.isoformat()]
    elif report_type == ReportExport.ReportType.KYC:
        from apps.kyc.models import UserKYC

        yield ["user_email", "document_type", "document_number_masked", "status", "created_at"]
        for k in UserKYC.objects.select_related("user").iterator():
            yield [k.user.email, k.document_type, k.document_number_masked, k.status, k.created_at.isoformat()]
    elif report_type == ReportExport.ReportType.AUDIT:
        yield ["created_at", "actor", "action", "target_type", "target_id", "ip_address"]
        for a in AdminAuditLog.objects.select_related("actor").iterator():
            yield [a.created_at.isoformat(), a.actor.email if a.actor else "", a.action,
                   a.target_type, a.target_id, a.ip_address or ""]


@shared_task
def generate_csv_report(export_id: str):
    export = ReportExport.objects.get(id=export_id)
    try:
        buf = io.StringIO()
        csv.writer(buf).writerows(_rows(export.report_type))
        export.file.save(f"{export.report_type.lower()}_{export.id}.csv", ContentFile(buf.getvalue().encode()))
        export.status = ReportExport.Status.DONE
    except Exception as exc:  # noqa: BLE001 - we want to record any failure
        export.status = ReportExport.Status.FAILED
        export.error = str(exc)
    export.save()
