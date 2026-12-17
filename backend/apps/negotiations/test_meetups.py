from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.repairs.models import Store

from . import services
from .models import Listing, Negotiation
from .tests import make_user


@override_settings(ROOT_URLCONF="apps.negotiations.tests")
class MeetupStoresTest(APITestCase):
    def setUp(self):
        self.seller = make_user(41)
        self.buyer = make_user(42)
        self.outsider = make_user(43)

        self.listing = Listing.objects.create(
            seller=self.seller,
            category="phone",
            brand="Test Brand",
            model_name="Test Model",
            condition=Listing.Condition.GOOD,
            age_months=6,
            mrp=Decimal("30000.00"),
            asking_price=Decimal("20000.00"),
            fulfillment_mode=Listing.FulfillmentMode.SAFE_MEETUP,
        )
        self.negotiation = services.place_bid(
            self.buyer,
            Decimal("15000.00"),
            listing_id=self.listing.pk,
        )
        self.url = f"/api/negotiations/{self.negotiation.pk}/meetup-stores/"
        self.locations = {
            "buyer": {"lat": 28.63, "lng": 77.20},
            "seller": {"lat": 28.63, "lng": 77.24},
            "radius_km": 5,
        }

    def create_store(self, name, gstin, longitude, *, verified=True):
        return Store.objects.create(
            owner=self.outsider,
            name=name,
            gstin=gstin,
            address="New Delhi",
            pincode="110001",
            latitude=28.63,
            longitude=longitude,
            is_verified=verified,
        )

    def test_returns_only_verified_stores_in_radius_nearest_first(self):
        self.create_store("Farther Hub", "07ABCDE1234F1Z2", 77.25)
        self.create_store("Nearest Hub", "07ABCDE1234F2Z1", 77.22)
        self.create_store("Outside Radius", "07ABCDE1234F3Z0", 77.50)
        self.create_store("Unverified Hub", "07ABCDE1234F4Z9", 77.22, verified=False)

        services.respond(self.seller, self.negotiation.pk, accept=True)
        self.client.force_authenticate(self.buyer)

        response = self.client.post(self.url, self.locations, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [store["name"] for store in response.data],
            ["Nearest Hub", "Farther Hub"],
        )
        self.assertTrue(response.data[0]["directions_url"])

    def test_outsider_cannot_request_meetup_stores(self):
        services.respond(self.seller, self.negotiation.pk, accept=True)
        self.client.force_authenticate(self.outsider)

        response = self.client.post(self.url, self.locations, format="json")

        self.assertEqual(response.status_code, 404, response.data)

    def test_offer_must_be_accepted_and_lock_must_still_be_active(self):
        self.client.force_authenticate(self.buyer)

        response = self.client.post(self.url, self.locations, format="json")
        self.assertEqual(response.status_code, 400, response.data)

        services.respond(self.seller, self.negotiation.pk, accept=True)
        Negotiation.objects.filter(pk=self.negotiation.pk).update(
            locked_until=timezone.now() - timedelta(seconds=1),
        )

        response = self.client.post(self.url, self.locations, format="json")
        self.assertEqual(response.status_code, 400, response.data)

    def test_invalid_coordinates_are_rejected(self):
        services.respond(self.seller, self.negotiation.pk, accept=True)
        self.client.force_authenticate(self.seller)

        response = self.client.post(
            self.url,
            {
                **self.locations,
                "buyer": {"lat": 91, "lng": 77.20},
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("lat", response.data["buyer"])
