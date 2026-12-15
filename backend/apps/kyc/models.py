import uuid

from django.conf import settings
from django.db import models


def kyc_upload_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    # random file name so nobody can guess the URL from the user's name
    return f"kyc_docs/{instance.user_id}/{uuid.uuid4().hex}.{ext}"


class UserKYC(models.Model):
    class DocType(models.TextChoices):
        AADHAAR = "AADHAAR", "Aadhaar"
        PAN = "PAN", "PAN"
        DRIVING_LICENSE = "DRIVING_LICENSE", "Driving licence"
        VOTER_ID = "VOTER_ID", "Voter ID"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="kyc"
    )
    document_type = models.CharField(max_length=20, choices=DocType.choices)
    # ONLY the masked number is ever stored. The raw number is never saved anywhere.
    document_number_masked = models.CharField(max_length=64)
    document_file = models.FileField(upload_to=kyc_upload_path)
    ocr_extracted_data = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    rejection_reason = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="kyc_reviews",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} - {self.status}"
