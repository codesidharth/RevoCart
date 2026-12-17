from decimal import Decimal

from django.core.validators import RegexValidator
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import RepairTicket, Store


class StoreSerializer(serializers.ModelSerializer):
    gstin = serializers.CharField(validators=[
        RegexValidator(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$", "Invalid GSTIN."),
        UniqueValidator(queryset=Store.objects.all()),
    ])
    pincode = serializers.RegexField(r"^[1-9]\d{5}$")
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)

    class Meta:
        model = Store
        fields = ["id", "name", "gstin", "address", "pincode", "latitude", "longitude",
                  "supports_onsite_repair", "is_verified"]
        read_only_fields = ["id", "is_verified"]


class PublicStoreSerializer(serializers.ModelSerializer):
    distance_km = serializers.FloatField()

    class Meta:
        model = Store
        fields = ["id", "name", "address", "pincode", "latitude", "longitude",
                  "supports_onsite_repair", "distance_km"]


class NearbySerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)
    radius_km = serializers.FloatField(min_value=0.1, max_value=50, default=10)


class TicketSerializer(serializers.ModelSerializer):
    """Customer view: includes the hand-off code."""

    store = serializers.PrimaryKeyRelatedField(queryset=Store.objects.filter(is_verified=True))

    class Meta:
        model = RepairTicket
        fields = ["id", "store", "device_category", "device_model", "issue", "description",
                  "service_mode", "slot", "status", "quote_amount", "quote_approved", "handoff_code"]
        read_only_fields = ["id", "status", "quote_amount", "quote_approved", "handoff_code"]

    def validate_slot(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Choose a future time slot.")
        return value


class PartnerTicketSerializer(TicketSerializer):
    """Store view: never exposes the hand-off code."""

    class Meta(TicketSerializer.Meta):
        fields = [f for f in TicketSerializer.Meta.fields if f != "handoff_code"]


class PartnerUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RepairTicket.Status.choices)
    quote_amount = serializers.DecimalField(max_digits=10, decimal_places=2,
                                            min_value=Decimal("1"), required=False)
    handoff_code = serializers.CharField(required=False)


class QuoteDecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()


class StoreVerifySerializer(serializers.Serializer):
    store_id = serializers.UUIDField()
    approve = serializers.BooleanField()
