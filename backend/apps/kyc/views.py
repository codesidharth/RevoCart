from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.utils import log_admin_action
from apps.authentication.permissions import IsStaffSuperuser

from .models import UserKYC
from .serializers import (
    AdminKYCDecisionSerializer,
    AdminKYCSerializer,
    KYCStatusSerializer,
    KYCSubmitSerializer,
)
from .tasks import run_ocr_helper


class KYCSubmitView(APIView):
    """POST /api/kyc/submit/  (multipart: document_type, document_number, document_file)"""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        ser = KYCSubmitSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        kyc = ser.save()
        # Run OCR after the DB transaction is committed; it never blocks the user.
        transaction.on_commit(lambda: run_ocr_helper.delay(str(kyc.id)))
        return Response(KYCStatusSerializer(kyc).data, status=status.HTTP_201_CREATED)


class KYCStatusView(APIView):
    """GET /api/kyc/status/"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        kyc = getattr(request.user, "kyc", None)
        if not kyc:
            return Response({"status": "NOT_SUBMITTED"})
        return Response(KYCStatusSerializer(kyc).data)


class AdminKYCQueueView(APIView):
    """
    GET  /api/admin/kyc/queue/  -> list PENDING submissions
    POST /api/admin/kyc/queue/  -> {kyc_id, action: approve|reject, note}
    """

    permission_classes = [IsStaffSuperuser]

    def get(self, request):
        qs = UserKYC.objects.filter(status=UserKYC.Status.PENDING).select_related("user").order_by("created_at")
        return Response(AdminKYCSerializer(qs, many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request):
        ser = AdminKYCDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        kyc = UserKYC.objects.select_for_update().filter(id=d["kyc_id"]).first()
        if not kyc:
            return Response({"detail": "Submission not found."}, status=status.HTTP_404_NOT_FOUND)
        if kyc.status != UserKYC.Status.PENDING:
            return Response({"detail": "Already reviewed."}, status=status.HTTP_409_CONFLICT)

        before = kyc.status
        kyc.status = UserKYC.Status.APPROVED if d["action"] == "approve" else UserKYC.Status.REJECTED
        kyc.rejection_reason = d.get("note", "") if d["action"] == "reject" else ""
        kyc.verified_by = request.user
        kyc.verified_at = timezone.now()
        kyc.save()

        log_admin_action(
            request,
            action=f"KYC_{d['action'].upper()}",
            target_type="UserKYC",
            target_id=kyc.id,
            diff={"status": [before, kyc.status], "note": d.get("note", "")},
        )
        return Response(AdminKYCSerializer(kyc, context={"request": request}).data)
