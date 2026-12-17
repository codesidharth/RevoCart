import re
from decimal import Decimal

from rest_framework import serializers

from .models import Listing, Negotiation, Offer


MAX_PHOTO_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
ACCESSORY_CHOICES = ("box", "charger", "bill")
FLAW_CHOICES = ("screen", "battery", "camera", "speaker", "body")

PHOTO_FIELDS = (
    "photo_front",
    "photo_back",
    "photo_sides",
    "photo_imei",
)


class ListingSerializer(serializers.ModelSerializer):
    imei = serializers.CharField(
        max_length=15,
        required=False,
        allow_blank=True,
        write_only=True,
    )
    photo_imei = serializers.ImageField(required=True, write_only=True)
    accessories = serializers.ListField(
        child=serializers.ChoiceField(choices=ACCESSORY_CHOICES),
        max_length=len(ACCESSORY_CHOICES),
        required=False,
    )
    flaws = serializers.ListField(
        child=serializers.ChoiceField(choices=FLAW_CHOICES),
        max_length=len(FLAW_CHOICES),
        required=False,
    )

    class Meta:
        model = Listing
        fields = [
            "id",
            "seller",
            "category",
            "brand",
            "model_name",
            "variant",
            "condition",
            "age_months",
            "mrp",
            "asking_price",
            "description",
            "imei",
            "flaws",
            "accessories",
            "fulfillment_mode",
            "photo_front",
            "photo_back",
            "photo_sides",
            "photo_imei",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "seller", "status", "created_at"]
        extra_kwargs = {
            "photo_front": {"required": True},
            "photo_back": {"required": True},
            "photo_sides": {"required": True},
        }

    def validate_imei(self, value):
        if not value:
            return value

        if not re.fullmatch(r"[0-9]{15}", value):
            raise serializers.ValidationError(
                "IMEI must contain exactly 15 digits."
            )

        checksum = 0
        for index, character in enumerate(value):
            digit = int(character)
            if index % 2 == 1:
                digit *= 2
                if digit > 9:
                    digit -= 9
            checksum += digit

        if checksum % 10 != 0:
            raise serializers.ValidationError("IMEI checksum is invalid.")

        return value

    def validate_accessories(self, values):
        if len(values) != len(set(values)):
            raise serializers.ValidationError("Select each accessory only once.")
        return values

    def validate_flaws(self, values):
        if len(values) != len(set(values)):
            raise serializers.ValidationError("Select each flaw only once.")
        return values

    def validate(self, attrs):
        errors = {}

        for field_name in PHOTO_FIELDS:
            photo = attrs.get(field_name)
            if photo is None:
                continue

            if photo.size > MAX_PHOTO_BYTES:
                errors[field_name] = "The photo must be 5 MB or smaller."
            elif photo.image.format not in ALLOWED_IMAGE_FORMATS:
                errors[field_name] = "Upload a JPEG, PNG, or WebP image."

        if errors:
            raise serializers.ValidationError(errors)

        return attrs

    def create(self, validated_data):
        private_photo = validated_data.pop("photo_imei")
        private_photo.seek(0)
        validated_data["serial_photo"] = private_photo.read()
        return super().create(validated_data)


class OfferSerializer(serializers.ModelSerializer):
    class Meta:
        model = Offer
        fields = ["by", "amount", "created_at"]


class NegotiationSerializer(serializers.ModelSerializer):
    offers = OfferSerializer(many=True, read_only=True)

    class Meta:
        model = Negotiation
        fields = [
            "id",
            "listing",
            "buyer",
            "status",
            "current_price",
            "last_offer_by",
            "rounds",
            "expires_at",
            "locked_until",
            "offers",
        ]


class BidSerializer(serializers.Serializer):
    listing_id = serializers.UUIDField(required=False)
    negotiation_id = serializers.UUIDField(required=False)
    amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("1"),
    )

    def validate(self, attrs):
        has_listing = "listing_id" in attrs
        has_negotiation = "negotiation_id" in attrs

        if has_listing == has_negotiation:
            raise serializers.ValidationError(
                "Send exactly one of listing_id or negotiation_id."
            )

        return attrs
