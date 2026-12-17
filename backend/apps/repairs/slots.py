from django.db import transaction
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.kyc.permissions import IsKYCApproved

from .models import RepairSlot, RepairTicket, Store
from .serializers import TicketSerializer


VERIFIED_USER = [IsAuthenticated, IsKYCApproved]


class SlotAlreadyBooked(APIException):
    status_code = 409
    default_detail = "This repair slot has already been booked."
    default_code = "slot_already_booked"


class RepairSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = RepairSlot
        fields = ["id", "starts_at"]
        read_only_fields = ["id"]

    def validate_starts_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Choose a future time slot.")
        return value


class AvailableRepairSlotsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = RepairSlotSerializer

    def get_queryset(self):
        store = get_object_or_404(
            Store,
            pk=self.kwargs["pk"],
            is_verified=True,
            supports_onsite_repair=True,
        )
        existing_ticket = RepairTicket.objects.filter(
            store_id=OuterRef("store_id"),
            slot=OuterRef("starts_at"),
        )

        return store.repair_slots.filter(
            starts_at__gt=timezone.now(),
        ).filter(~Exists(existing_ticket))


class PublishRepairSlotView(generics.CreateAPIView):
    permission_classes = VERIFIED_USER
    serializer_class = RepairSlotSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        store = get_object_or_404(
            Store.objects.select_for_update(),
            pk=self.kwargs["pk"],
            owner=self.request.user,
            is_verified=True,
            supports_onsite_repair=True,
        )
        starts_at = serializer.validated_data["starts_at"]

        if starts_at <= timezone.now():
            raise ValidationError({"starts_at": "Choose a future time slot."})

        if store.repair_slots.filter(starts_at=starts_at).exists():
            raise ValidationError({"starts_at": "This slot is already published."})

        serializer.save(store=store)


class BookRepairView(generics.CreateAPIView):
    permission_classes = VERIFIED_USER
    serializer_class = TicketSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        customer = self.request.user
        store = get_object_or_404(
            Store.objects.select_for_update(),
            pk=serializer.validated_data["store"].pk,
            is_verified=True,
            supports_onsite_repair=True,
        )

        if store.owner_id == customer.pk:
            raise ValidationError("You cannot book your own store.")

        starts_at = serializer.validated_data["slot"]
        slot = (
            RepairSlot.objects.select_for_update()
            .filter(store=store, starts_at=starts_at)
            .first()
        )

        if slot is None or slot.starts_at <= timezone.now():
            raise ValidationError({"slot": "Choose a published future slot."})

        if RepairTicket.objects.filter(store=store, slot=slot.starts_at).exists():
            raise SlotAlreadyBooked()

        serializer.save(customer=customer, store=store, slot=slot.starts_at)
