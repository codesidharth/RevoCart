import uuid

from django.conf import settings
from django.db import models


class AdminAuditLog(models.Model):
    """
    Append-only record of every staff action (KYC, stores, catalog, escrow, repairs).
    Rows can be created but never edited or deleted through the ORM.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="audit_entries"
    )
    action = models.CharField(max_length=64)        # e.g. "KYC_APPROVE"
    target_type = models.CharField(max_length=64)   # e.g. "UserKYC"
    target_id = models.CharField(max_length=64)
    diff = models.JSONField(default=dict, blank=True)  # what changed
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Audit log entries are append-only and cannot be edited.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Audit log entries cannot be deleted.")

    def __str__(self):
        return f"{self.action} on {self.target_type}:{self.target_id}"


class ReportExport(models.Model):
    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        DONE = "DONE", "Done"
        FAILED = "FAILED", "Failed"

    class ReportType(models.TextChoices):
        USERS = "USERS", "Users"
        KYC = "KYC", "KYC submissions"
        AUDIT = "AUDIT", "Audit log"
        # SALES / COMMISSION are added once Bhavesh's orders app exists.

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    report_type = models.CharField(max_length=20, choices=ReportType.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    file = models.FileField(upload_to="reports/", blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
