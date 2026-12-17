from decimal import Decimal

from django.test import override_settings
from rest_framework.test import APITestCase

from . import services
from .models import Listing, Message
from .tests import make_user


@override_settings(ROOT_URLCONF="apps.negotiations.tests")
class NegotiationChatTest(APITestCase):
    def setUp(self):
        self.seller = make_user(31)
        self.buyer = make_user(32)
        self.outsider = make_user(33)

        listing = Listing.objects.create(
            seller=self.seller,
            category="phone",
            brand="Test Brand",
            model_name="Test Model",
            condition=Listing.Condition.GOOD,
            age_months=6,
            mrp=Decimal("30000.00"),
            asking_price=Decimal("20000.00"),
        )
        negotiation = services.place_bid(
            self.buyer,
            Decimal("15000.00"),
            listing_id=listing.pk,
        )
        self.url = f"/api/negotiations/{negotiation.pk}/messages/"

    def test_contact_details_are_masked_before_storage(self):
        self.client.force_authenticate(self.buyer)

        response = self.client.post(
            self.url,
            {"body": "Call +91 98765-43210 or email seller@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        expected_body = "Call [hidden] or email [hidden]"
        self.assertEqual(response.data["body"], expected_body)

        message = Message.objects.get(pk=response.data["id"])
        self.assertEqual(message.body, expected_body)
        self.assertEqual(message.sender_id, self.buyer.pk)

        self.client.force_authenticate(self.seller)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["results"][0]["body"], expected_body)

    def test_outsider_cannot_read_or_send_messages(self):
        self.client.force_authenticate(self.outsider)

        self.assertEqual(self.client.get(self.url).status_code, 404)

        response = self.client.post(
            self.url,
            {"body": "Hello"},
            format="json",
        )

        self.assertEqual(response.status_code, 404, response.data)
        self.assertFalse(Message.objects.exists())

    def test_unverified_user_cannot_read_or_send_messages(self):
        unverified = make_user(34, verified=False)
        self.client.force_authenticate(unverified)

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["code"], "kyc_required")

        response = self.client.post(
            self.url,
            {"body": "Hello"},
            format="json",
        )
        self.assertEqual(response.status_code, 403, response.data)
        self.assertFalse(Message.objects.exists())
