from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.crypto import constant_time_compare
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.utils import log_admin_action
from apps.authentication.permissions import IsStaffSuperuser
from apps.kyc.permissions import IsKYCApproved

from . import serializers as repair_serializers
from .models import RepairTicket, Store


VERIFIED = [IsAuthenticated, IsKYCApproved]
Status = RepairTicket.Status

PARTNER_MOVES = {
    Status.BOOKED: Status.DEVICE_RECEIVED,
    Status.DEVICE_RECEIVED: Status.DIAGNOSED_QUOTE_SHARED,
    Status.IN_REPAIR: Status.READY_FOR_PICKUP,
    Status.READY_FOR_PICKUP: Status.COMPLETED,
}

HANDOFF_STATUSES = {
    Status.COMPLETED,
    Status.REJECTED_RETURNED,
}


def validated_data(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class StoreRegister(generics.ListCreateAPIView):
    serializer_class = repair_serializers.StoreSerializer
    permission_classes = VERIFIED

    def get_queryset(self):
        return Store.objects.filter(owner=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class AdminStoreVerify(APIView):
    permission_classes = [IsStaffSuperuser]

    def get(self, request):
        stores = Store.objects.filter(is_verified=False).order_by("created_at")
        return Response(
            repair_serializers.StoreSerializer(stores, many=True).data
        )

    @transaction.atomic
    def post(self, request):
        data = validated_data(repair_serializers.StoreVerifySerializer, request.data)
        store = get_object_or_404(Store.objects.select_for_update(), pk=data["store_id"])
        previous = store.is_verified
        store.is_verified = data["approve"]
        store.save(update_fields=["is_verified"])

        log_admin_action(
            request,
            "STORE_VERIFY",
            "Store",
            store.pk,
            {"is_verified": [previous, store.is_verified]},
        )
        return Response(repair_serializers.StoreSerializer(store).data)


class MyRepairs(generics.ListAPIView):
    serializer_class = repair_serializers.TicketSerializer
    permission_classes = VERIFIED

    def get_queryset(self):
        return RepairTicket.objects.filter(customer=self.request.user)


class QuoteDecision(APIView):
    permission_classes = VERIFIED

    @transaction.atomic
    def patch(self, request, pk):
        data = validated_data(repair_serializers.QuoteDecisionSerializer, request.data)
        ticket = get_object_or_404(
            RepairTicket.objects.select_for_update(),
            pk=pk,
            customer=request.user,
        )

        if (
            ticket.status != Status.DIAGNOSED_QUOTE_SHARED
            or ticket.quote_approved is not None
        ):
            raise ValidationError("There is no quote waiting for your decision.")

        ticket.quote_approved = data["approve"]
        if ticket.quote_approved:
            ticket.status = Status.IN_REPAIR

        ticket.save(update_fields=["quote_approved", "status"])
        return Response(repair_serializers.TicketSerializer(ticket).data)


class PartnerRepairs(generics.ListAPIView):
    serializer_class = repair_serializers.PartnerTicketSerializer
    permission_classes = VERIFIED

    def get_queryset(self):
        return RepairTicket.objects.filter(
            store__owner=self.request.user,
            store__is_verified=True,
        )


class PartnerRepairUpdate(APIView):
    permission_classes = VERIFIED

    @transaction.atomic
    def patch(self, request, pk):
        data = validated_data(repair_serializers.PartnerUpdateSerializer, request.data)
        ticket = get_object_or_404(
            RepairTicket.objects.select_for_update(),
            pk=pk,
            store__owner=request.user,
            store__is_verified=True,
        )

        next_status = PARTNER_MOVES.get(ticket.status)
        if (
            ticket.status == Status.DIAGNOSED_QUOTE_SHARED
            and ticket.quote_approved is False
        ):
            next_status = Status.REJECTED_RETURNED

        requested_status = data["status"]
        if requested_status != next_status:
            raise ValidationError(
                f"Cannot move from {ticket.status} to {requested_status}."
            )

        if requested_status in HANDOFF_STATUSES:
            provided_code = data.get("handoff_code", "").upper()
            if not constant_time_compare(provided_code, ticket.handoff_code):
                raise ValidationError({"handoff_code": "Wrong hand-off code."})

        if requested_status == Status.DIAGNOSED_QUOTE_SHARED:
            if "quote_amount" not in data:
                raise ValidationError({"quote_amount": "A diagnostic quote is required."})
            ticket.quote_amount = data["quote_amount"]

        ticket.status = requested_status
        ticket.save(update_fields=["status", "quote_amount"])

        return Response(repair_serializers.PartnerTicketSerializer(ticket).data)


class AdminRepairs(generics.ListAPIView):
    serializer_class = repair_serializers.PartnerTicketSerializer
    permission_classes = [IsStaffSuperuser]
    queryset = RepairTicket.objects.all()
