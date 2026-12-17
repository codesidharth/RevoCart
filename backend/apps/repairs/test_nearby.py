from django.test import override_settings
from django.urls import include, path
from rest_framework.test import APITestCase

from apps.authentication.models import User

from .models import Store


urlpatterns = [
    path("api/", include("apps.repairs.urls")),
]

NEARBY_URL = "/api/stores/nearby/"


@override_settings(ROOT_URLCONF=__name__)
class NearbyStoresTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email="nearby-store-owner@example.com",
            phone="9000000061",
            password="TestPassword123!",
            full_name="Test Store Owner",
            is_active=True,
        )

        cls.create_store("Nearest Repair Store", "07ABCDE1234F1Z2", 77.22)
        cls.create_store(
            "Nearby Retail Store",
            "07ABCDE1234F2Z1",
            77.25,
            pincode="110002",
            repair=False,
        )
        cls.create_store(
            "Within 10 km",
            "07ABCDE1234F3Z0",
            77.30,
            pincode="110002",
        )
        cls.create_store(
            "Within 25 km",
            "07ABCDE1234F4Z9",
            77.42,
            pincode="110002",
        )
        cls.create_store(
            "Outside 25 km",
            "07ABCDE1234F5Z8",
            77.54,
            pincode="110002",
        )
        cls.create_store(
            "Unverified Store",
            "07ABCDE1234F6Z7",
            77.22,
            verified=False,
        )

    @classmethod
    def create_store(
        cls,
        name,
        gstin,
        longitude,
        *,
        pincode="110001",
        repair=True,
        verified=True,
    ):
        return Store.objects.create(
            owner=cls.owner,
            name=name,
            gstin=gstin,
            address="New Delhi",
            pincode=pincode,
            latitude=28.63,
            longitude=longitude,
            supports_onsite_repair=repair,
            is_verified=verified,
        )

    def search(self, **query):
        return self.client.get(NEARBY_URL, query)

    def test_supported_radii_return_verified_stores_nearest_first(self):
        nearest = ["Nearest Repair Store", "Nearby Retail Store"]
        expected_by_radius = {
            5: nearest,
            10: nearest + ["Within 10 km"],
            25: nearest + ["Within 10 km", "Within 25 km"],
        }

        for radius, expected in expected_by_radius.items():
            with self.subTest(radius_km=radius):
                response = self.search(lat=28.63, lng=77.22, radius_km=radius)

                self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual(
                    [store["name"] for store in response.data],
                    expected,
                )

                distances = [store["distance_km"] for store in response.data]
                self.assertEqual(distances, sorted(distances))
                self.assertTrue(all(distance <= radius for distance in distances))
                self.assertTrue(
                    response.data[0]["directions_url"].startswith(
                        "https://www.google.com/maps/dir/"
                    )
                )

    def test_repair_only_excludes_retail_store(self):
        response = self.search(
            lat=28.63,
            lng=77.22,
            radius_km=5,
            repair_only="true",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [store["name"] for store in response.data],
            ["Nearest Repair Store"],
        )
        self.assertTrue(response.data[0]["supports_onsite_repair"])

    def test_pincode_search_uses_verified_store_center(self):
        response = self.search(pincode="110001", radius_km=5)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [store["name"] for store in response.data],
            ["Nearest Repair Store", "Nearby Retail Store"],
        )
        self.assertEqual(response.data[0]["distance_km"], 0.0)

    def test_pincode_without_verified_pin_returns_validation_error(self):
        response = self.search(pincode="999999")

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("pincode", response.data)

    def test_invalid_location_or_radius_returns_validation_error(self):
        invalid_queries = [
            {},
            {"lat": 28.63},
            {"lng": 77.22},
            {"lat": 91, "lng": 77.22},
            {"lat": 28.63, "lng": 181},
            {"lat": "NaN", "lng": 77.22},
            {"lat": 28.63, "lng": 77.22, "pincode": "110001"},
            {"lat": 28.63, "lng": 77.22, "radius_km": 15},
            {"pincode": "11001"},
        ]

        for query in invalid_queries:
            with self.subTest(query=query):
                response = self.search(**query)
                self.assertEqual(response.status_code, 400, response.data)
