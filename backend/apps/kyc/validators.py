"""
ID-number validation (regex) + masking.
Masking rule: we keep only the last 4 characters.
"""
import re

from django.conf import settings
from rest_framework import serializers

PATTERNS = {
    "AADHAAR": re.compile(r"^[2-9][0-9]{11}$"),
    "PAN": re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$"),
    "DRIVING_LICENSE": re.compile(r"^[A-Z]{2}[0-9]{2}[0-9]{11}$"),
    "VOTER_ID": re.compile(r"^[A-Z]{3}[0-9]{7}$"),
}

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "pdf"}


def normalize(number: str) -> str:
    return re.sub(r"[\s-]", "", number or "").upper()


def validate_id_number(doc_type: str, number: str) -> str:
    """Returns the cleaned number or raises a validation error."""
    cleaned = normalize(number)
    pattern = PATTERNS.get(doc_type)
    if not pattern or not pattern.match(cleaned):
        raise serializers.ValidationError(f"Invalid {doc_type.replace('_', ' ').title()} number format.")
    return cleaned


def mask_id_number(doc_type: str, cleaned: str) -> str:
    last4 = cleaned[-4:]
    if doc_type == "AADHAAR":
        return f"XXXX-XXXX-{last4}"
    return "X" * (len(cleaned) - 4) + last4


def validate_upload(file):
    ext = file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise serializers.ValidationError("Upload a JPG, PNG or PDF file.")
    if file.size > settings.KYC_MAX_UPLOAD_BYTES:
        raise serializers.ValidationError("File too large (max 5 MB).")
    return file
