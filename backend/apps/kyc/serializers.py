from rest_framework import serializers

from .models import UserKYC
from .validators import mask_id_number, validate_id_number, validate_upload


class KYCSubmitSerializer(serializers.Serializer):
    document_type = serializers.ChoiceField(choices=UserKYC.DocType.choices)
    document_number = serializers.CharField(write_only=True, max_length=40)
    document_file = serializers.FileField(validators=[validate_upload])

    def validate(self, attrs):
        cleaned = validate_id_number(attrs["document_type"], attrs["document_number"])
        attrs["masked"] = mask_id_number(attrs["document_type"], cleaned)
        del attrs["document_number"]  # raw number is dropped right here
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        existing = getattr(user, "kyc", None)
        if existing and existing.status in (UserKYC.Status.PENDING, UserKYC.Status.APPROVED):
            raise serializers.ValidationError("A KYC submission is already pending or approved.")
        data = {
            "document_type": validated_data["document_type"],
            "document_number_masked": validated_data["masked"],
            "document_file": validated_data["document_file"],
            "status": UserKYC.Status.PENDING,
            "rejection_reason": "",
            "verified_by": None,
            "verified_at": None,
            "ocr_extracted_data": {},
        }
        if existing:  # re-upload after rejection
            for k, v in data.items():
                setattr(existing, k, v)
            existing.save()
            return existing
        return UserKYC.objects.create(user=user, **data)


class KYCStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserKYC
        fields = ("status", "document_type", "document_number_masked", "rejection_reason", "created_at")


class AdminKYCSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    document_url = serializers.SerializerMethodField()

    class Meta:
        model = UserKYC
        fields = (
            "id", "user_email", "user_name", "document_type", "document_number_masked",
            "document_url", "ocr_extracted_data", "status", "rejection_reason", "created_at",
        )

    def get_document_url(self, obj):
        request = self.context.get("request")
        url = obj.document_file.url
        return request.build_absolute_uri(url) if request else url


class AdminKYCDecisionSerializer(serializers.Serializer):
    kyc_id = serializers.UUIDField()
    action = serializers.ChoiceField(choices=["approve", "reject"])
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate(self, attrs):
        if attrs["action"] == "reject" and not attrs.get("note", "").strip():
            raise serializers.ValidationError({"note": "Give the customer a helpful reason for rejection."})
        return attrs
