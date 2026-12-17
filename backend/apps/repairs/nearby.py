from math import isfinite

from django.db import connection
from django.db.models import Avg
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .geo import distance_km
from .models import Store
from .serializers import PublicStoreSerializer


# Match the store geography expression used by migration 0002.
STORE_POINT = "ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)"
SEARCH_POINT = "ST_SetSRID(ST_MakePoint(%s, %s), 4326)"


class NearbyStoreQuerySerializer(serializers.Serializer):
    lat = serializers.FloatField(
        min_value=-90,
        max_value=90,
        required=False,
    )
    lng = serializers.FloatField(
        min_value=-180,
        max_value=180,
        required=False,
    )
    pincode = serializers.RegexField(
        regex=r"^[1-9][0-9]{5}$",
        required=False,
    )
    radius_km = serializers.ChoiceField(choices=[5, 10, 25], default=10)
    repair_only = serializers.BooleanField(default=False)

    def validate(self, attrs):
        has_latitude = "lat" in attrs
        has_longitude = "lng" in attrs
        has_pincode = "pincode" in attrs

        if has_latitude != has_longitude:
            raise serializers.ValidationError("Send both lat and lng together.")

        if has_latitude == has_pincode:
            raise serializers.ValidationError(
                "Send either lat and lng or a pincode."
            )

        if has_latitude:
            for field_name in ("lat", "lng"):
                if not isfinite(attrs[field_name]):
                    raise serializers.ValidationError(
                        {field_name: "Enter a finite coordinate."}
                    )

        return attrs


class NearbyStoreSerializer(PublicStoreSerializer):
    directions_url = serializers.SerializerMethodField()

    class Meta(PublicStoreSerializer.Meta):
        fields = [*PublicStoreSerializer.Meta.fields, "directions_url"]

    def get_directions_url(self, store):
        return (
            "https://www.google.com/maps/dir/?api=1"
            f"&destination={store.latitude},{store.longitude}"
        )


def coordinates_for_pincode(pincode):
    center = Store.objects.filter(
        is_verified=True,
        pincode=pincode,
    ).aggregate(
        latitude=Avg("latitude"),
        longitude=Avg("longitude"),
    )

    if center["latitude"] is None:
        raise ValidationError(
            {
                "pincode": (
                    "No verified store pin is available for this pincode. "
                    "Search using latitude and longitude."
                )
            }
        )

    return center["latitude"], center["longitude"]


def find_nearby_stores(latitude, longitude, radius_km, *, repair_only=False):
    stores = Store.objects.filter(is_verified=True)

    if repair_only:
        stores = stores.filter(supports_onsite_repair=True)

    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id,
                       ST_DistanceSphere(
                           {STORE_POINT},
                           {SEARCH_POINT}
                       ) / 1000.0 AS distance_km
                FROM repairs_store
                WHERE is_verified
                  AND (NOT %s OR supports_onsite_repair)
                  AND ST_DWithin(
                      ({STORE_POINT})::geography,
                      ({SEARCH_POINT})::geography,
                      %s,
                      false
                  )
                ORDER BY distance_km, id
                """,
                [
                    longitude,
                    latitude,
                    repair_only,
                    longitude,
                    latitude,
                    radius_km * 1000,
                ],
            )
            rows = cursor.fetchall()

        stores_by_id = stores.in_bulk([store_id for store_id, _ in rows])
        results = []

        for store_id, kilometers in rows:
            store = stores_by_id.get(store_id)
            if store is not None:
                store.distance_km = round(kilometers, 2)
                results.append(store)

        return results

    # SQLite development environments use the existing Haversine helper.
    matches = []

    for store in stores.iterator():
        kilometers = distance_km(
            latitude,
            longitude,
            store.latitude,
            store.longitude,
        )
        if kilometers <= radius_km:
            matches.append((kilometers, store))

    matches.sort(key=lambda match: (match[0], match[1].pk))
    results = []

    for kilometers, store in matches:
        store.distance_km = round(kilometers, 2)
        results.append(store)

    return results


class NearbyStoresView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        serializer = NearbyStoreQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        query = serializer.validated_data

        if "pincode" in query:
            latitude, longitude = coordinates_for_pincode(query["pincode"])
        else:
            latitude, longitude = query["lat"], query["lng"]

        stores = find_nearby_stores(
            latitude,
            longitude,
            query["radius_km"],
            repair_only=query["repair_only"],
        )

        return Response(NearbyStoreSerializer(stores, many=True).data)
