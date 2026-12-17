import uuid

from django.conf import settings
from django.db import models
from django.utils.crypto import get_random_string


def new_handoff_code():
    return get_random_string(6, "ABCDEFGHJKLMNPQRSTUVWXYZ23456789")


class Store(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="stores",
    )
    name = models.CharField(max_length=150)
    gstin = models.CharField(max_length=15, unique=True)
    address = models.TextField()
    pincode = models.CharField(max_length=6)
    latitude = models.FloatField()
    longitude = models.FloatField()
    supports_onsite_repair = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class RepairTicket(models.Model):
    class Status(models.TextChoices):
        BOOKED = "BOOKED"
        DEVICE_RECEIVED = "DEVICE_RECEIVED"
        DIAGNOSED_QUOTE_SHARED = "DIAGNOSED_QUOTE_SHARED"
        IN_REPAIR = "IN_REPAIR"
        READY_FOR_PICKUP = "READY_FOR_PICKUP"
        COMPLETED = "COMPLETED"
        REJECTED_RETURNED = "REJECTED_RETURNED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="repairs",
    )
    store = models.ForeignKey(
        Store,
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    device_category = models.CharField(max_length=50)
    device_model = models.CharField(max_length=120)
    issue = models.CharField(
        max_length=20,
        choices=[
            (issue, issue)
            for issue in ("SCREEN", "BATTERY", "WATER_DAMAGE", "MOTHERBOARD", "AUDIO")
        ],
    )
    description = models.TextField(blank=True)
    service_mode = models.CharField(
        max_length=10,
        choices=[("PICKUP", "PICKUP"), ("DROP_OFF", "DROP_OFF")],
    )
    slot = models.DateTimeField()
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.BOOKED,
    )
    quote_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    quote_approved = models.BooleanField(null=True)
    handoff_code = models.CharField(
        max_length=6,
        default=new_handoff_code,
        editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class RepairSlot(models.Model):
    store = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name="repair_slots",
    )
    starts_at = models.DateTimeField()

    class Meta:
        ordering = ["starts_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["store", "starts_at"],
                name="unique_repair_slot_per_store",
            )
        ]
