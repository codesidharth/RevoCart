from django.db import transaction
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.utils import log_admin_action
from apps.authentication.permissions import IsStaffSuperuser
from apps.kyc.permissions import IsKYCApproved

from . import services
from .models import Dispute, EscrowHold, WalletTransaction
from .serializers import (
    AdminDisputeSerializer,
    AdminEscrowSerializer,
    DisputeCreateInputSerializer,
    DisputeSerializer,
    EscrowReleaseInputSerializer,
    WalletSummarySerializer,
    WalletTransactionSerializer,
)


class StandardPagination(PageNumberPagination):
    """{count, next, previous, results} = Sidharth's Paginated<T> type."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


# ---------------------------------------------------------------------------
# Customer endpoints
# ---------------------------------------------------------------------------


class WalletSummaryView(APIView):
    """
    GET /api/wallet/summary/  -> balances, latest 20 transactions, cashback rules, promo codes, referral.
    Viewing needs login only; SPENDING wallet money (debit_wallet) and raising disputes need KYC.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(WalletSummarySerializer(services.wallet_summary(request.user)).data)


class WalletTransactionListView(ListAPIView):
    """GET /api/wallet/transactions/?page=2  -> full history, paginated."""

    permission_classes = [IsAuthenticated]
    serializer_class = WalletTransactionSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        return WalletTransaction.objects.filter(wallet__user=self.request.user).exclude(
            status=WalletTransaction.Status.CANCELLED
        )


class DisputeView(APIView):
    """
    GET  /api/wallet/disputes/  -> my disputes
    POST /api/wallet/disputes/  {"order_ref", "reason", "description"}  -> raise one (needs KYC)
    """

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsKYCApproved()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = Dispute.objects.filter(raised_by=request.user).select_related("escrow")
        return Response(DisputeSerializer(qs, many=True).data)

    def post(self, request):
        inp = DisputeCreateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        dispute = services.raise_dispute(request.user, **inp.validated_data)
        return Response(DisputeSerializer(dispute).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Admin endpoints (Sidharth's /admin "Orders & escrow" tab)
# ---------------------------------------------------------------------------


class AdminEscrowListView(ListAPIView):
    """GET /api/admin/escrow/?status=HELD"""

    permission_classes = [IsStaffSuperuser]
    serializer_class = AdminEscrowSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        qs = EscrowHold.objects.select_related("buyer", "seller", "released_by").prefetch_related("disputes")
        wanted = self.request.query_params.get("status")
        return qs.filter(status=wanted.upper()) if wanted else qs


class AdminEscrowReleaseView(APIView):
    """
    POST /api/admin/escrow/release/  {"escrow_id": "...", "action": "release" | "refund", "note": "..."}
    Moves the money, resolves any open dispute and writes the audit log - all in ONE transaction,
    so money never moves without an audit entry.
    """

    permission_classes = [IsStaffSuperuser]

    def post(self, request):
        inp = EscrowReleaseInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        data = inp.validated_data
        with transaction.atomic():
            escrow = services.settle_escrow(data["escrow_id"], data["action"], request.user, data["note"])
            log_admin_action(
                request,
                "ESCROW_RELEASE" if data["action"] == "release" else "ESCROW_REFUND",
                "EscrowHold",
                escrow.id,
                {"status": ["HELD", escrow.status], "amount": str(escrow.amount),
                 "order_ref": escrow.order_ref, "note": data["note"]},
            )
        return Response(AdminEscrowSerializer(escrow).data)


class AdminDisputeListView(ListAPIView):
    """GET /api/admin/disputes/?status=OPEN"""

    permission_classes = [IsStaffSuperuser]
    serializer_class = AdminDisputeSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        qs = Dispute.objects.select_related("escrow", "raised_by")
        wanted = self.request.query_params.get("status")
        return qs.filter(status=wanted.upper()) if wanted else qs
