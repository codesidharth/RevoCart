from math import atan2, cos, degrees, hypot, isfinite, radians, sin

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.kyc.permissions import IsKYCApproved
from apps.repairs.geo import distance_km
from apps.repairs.models import Store

from .models import Listing, Negotiation


class LocationSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)

    def validate(self, attrs):
        for field in ("lat", "lng"):
            if not isfinite(attrs[field]):
                raise serializers.ValidationError(
                    {field: "Enter a finite coordinate."}
                )
        return attrs


class MeetupRequestSerializer(serializers.Serializer):
    buyer = LocationSerializer()
    seller = LocationSerializer()
    radius_km = serializers.ChoiceField(choices=[5, 10, 25], default=10)


class MeetupStoreSerializer(serializers.ModelSerializer):
    distance_km = serializers.FloatField(read_only=True)
    directions_url = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = [
            "id",
            "name",
            "address",
            "pincode",
            "latitude",
            "longitude",
            "distance_km",
            "directions_url",
        ]

    def get_directions_url(self, store):
        return (
            "https://www.google.com/maps/dir/?api=1"
            f"&destination={store.latitude},{store.longitude}"
        )


def geographic_midpoint(buyer, seller):
    buyer_lat, buyer_lng = radians(buyer["lat"]), radians(buyer["lng"])
    seller_lat, seller_lng = radians(seller["lat"]), radians(seller["lng"])

    x = cos(buyer_lat) * cos(buyer_lng) + cos(seller_lat) * cos(seller_lng)
    y = cos(buyer_lat) * sin(buyer_lng) + cos(seller_lat) * sin(seller_lng)
    z = sin(buyer_lat) + sin(seller_lat)

    horizontal = hypot(x, y)
    if hypot(horizontal, z) < 1e-12:
        raise ValidationError("These coordinates have no unique midpoint.")

    return degrees(atan2(z, horizontal)), degrees(atan2(y, x))


class MeetupStoresView(APIView):
    permission_classes = [IsAuthenticated, IsKYCApproved]

    def post(self, request, pk):
        user = request.user
        negotiations = Negotiation.objects.select_related("listing").filter(
            Q(buyer=user) | Q(listing__seller=user)
        )
        negotiation = get_object_or_404(negotiations, pk=pk)
        listing = negotiation.listing

        if (
            listing.fulfillment_mode != Listing.FulfillmentMode.SAFE_MEETUP
            or listing.status != Listing.Status.ACTIVE
            or negotiation.status != Negotiation.Status.ACCEPTED
            or negotiation.locked_until is None
            or negotiation.locked_until <= timezone.now()
        ):
            raise ValidationError(
                "Meetup suggestions require an active, accepted safe-meetup offer."
            )

        serializer = MeetupRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        locations = serializer.validated_data
        latitude, longitude = geographic_midpoint(
            locations["buyer"],
            locations["seller"],
        )

        stores = Store.objects.filter(is_verified=True).only(
            "id", "name", "address", "pincode", "latitude", "longitude"
        )
        matches = []

        for store in stores.iterator():
            kilometers = distance_km(
                latitude,
                longitude,
                store.latitude,
                store.longitude,
            )
            if kilometers <= locations["radius_km"]:
                matches.append((kilometers, store))

        matches.sort(key=lambda result: (result[0], result[1].pk))
        selected = []

        for kilometers, store in matches:
            store.distance_km = round(kilometers, 2)
            selected.append(store)

        return Response(MeetupStoreSerializer(selected, many=True).data)
