import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Listing(models.Model):
    class Condition(models.TextChoices):
        LIKE_NEW = "LIKE_NEW", "Like new"
        EXCELLENT = "EXCELLENT", "Excellent"
        GOOD = "GOOD", "Good"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SOLD = "SOLD", "Sold"
        DELISTED = "DELISTED", "Delisted"

    class FulfillmentMode(models.TextChoices):
        SHIPPING = "SHIPPING", "Direct shipping"
        STORE_DROP_OFF = "STORE_DROP_OFF", "Store drop-off"
        SAFE_MEETUP = "SAFE_MEETUP", "Safe hub meetup"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="listings",
    )
    category = models.CharField(max_length=50)
    brand = models.CharField(max_length=80)
    model_name = models.CharField(max_length=120)
    variant = models.CharField(max_length=80, blank=True)
    condition = models.CharField(max_length=10, choices=Condition.choices)
    age_months = models.PositiveIntegerField(validators=[MinValueValidator(0)])
    mrp = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(1)],
    )
    asking_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(1)],
    )
    description = models.TextField(blank=True)
    imei = models.CharField(max_length=15, blank=True)
    flaws = models.JSONField(default=list, blank=True)
    accessories = models.JSONField(default=list, blank=True)
    fulfillment_mode = models.CharField(
        max_length=20,
        choices=FulfillmentMode.choices,
        default=FulfillmentMode.SHIPPING,
    )
    photo_front = models.ImageField(upload_to="listings/", blank=True)
    photo_back = models.ImageField(upload_to="listings/", blank=True)
    photo_sides = models.ImageField(upload_to="listings/", blank=True)
    photo_imei = models.ImageField(upload_to="listings/imei/", blank=True)
    serial_photo = models.BinaryField(null=True, editable=False)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.brand} {self.model_name} - {self.status}"


class Negotiation(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        COUNTERED = "COUNTERED", "Countered"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="negotiations",
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="negotiations",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.OPEN,
    )
    current_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(1)],
    )
    last_offer_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
    )
    rounds = models.PositiveSmallIntegerField(default=1)
    expires_at = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "buyer"],
                name="one_negotiation_per_buyer",
            )
        ]

    def __str__(self):
        return f"Negotiation {self.id} - {self.status}"


class Offer(models.Model):
    negotiation = models.ForeignKey(
        Negotiation,
        on_delete=models.CASCADE,
        related_name="offers",
    )
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(1)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Offer {self.amount} - {self.negotiation_id}"


class Message(models.Model):
    negotiation = models.ForeignKey(
        Negotiation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="negotiation_messages",
    )
    body = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
