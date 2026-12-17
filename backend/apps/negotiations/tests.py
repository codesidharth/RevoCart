from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory
from threading import Barrier

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connections
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import include, path
from django.utils import timezone
from PIL import Image
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.authentication.models import User
from apps.kyc.models import UserKYC

from . import services
from .models import Listing, Negotiation, Offer


urlpatterns = [
    path("api/", include("apps.negotiations.urls")),
]

LISTING_URL = "/api/listings/create/"
BID_URL = "/api/negotiations/bid/"
PHOTO_FIELDS = ("photo_front", "photo_back", "photo_sides", "photo_imei")


def make_user(number, verified=True):
    user = User.objects.create_user(
        email=f"u{number}@t.com",
        phone=f"90000000{number:02d}",
        password="Str0ng-Pass-123",
        full_name="Test User",
        is_active=True,
    )

    if verified:
        UserKYC.objects.create(
            user=user,
            document_type=UserKYC.DocType.PAN,
            document_number_masked="XXXXX1234X",
            document_file="test-document.png",
            status=UserKYC.Status.APPROVED,
        )

    return user


def make_listing_payload():
    payload = {
        "category": "phone",
        "brand": "Test Brand",
        "model_name": "Test Model",
        "condition": "GOOD",
        "age_months": 6,
        "mrp": 30000,
        "asking_price": 20000,
    }

    with BytesIO() as buffer:
        Image.new("RGB", (10, 10), color="white").save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

    for field_name in PHOTO_FIELDS:
        payload[field_name] = SimpleUploadedFile(
            f"{field_name}.png",
            image_bytes,
            content_type="image/png",
        )

    return payload


@override_settings(ROOT_URLCONF=__name__)
class NegotiationFlowTest(APITestCase):
    def setUp(self):
        media_root = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=media_root))
        self.seller = make_user(1)
        self.buyer = make_user(2)
        self.other = make_user(3)

    def post(self, user, url, data=None, *, format="json"):
        self.client.force_authenticate(User.objects.get(pk=user.pk))
        return self.client.post(url, data or {}, format=format)

    def create_listing(self):
        response = self.post(
            self.seller,
            LISTING_URL,
            make_listing_payload(),
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def test_kyc_required(self):
        response = self.post(make_user(4, verified=False), LISTING_URL)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "kyc_required")

    def test_rounds_and_accept(self):
        listing_id = self.create_listing()
        start = {"listing_id": listing_id, "amount": 15000}

        self.assertEqual(self.post(self.seller, BID_URL, start).status_code, 400)

        response = self.post(self.buyer, BID_URL, start)
        self.assertEqual(response.status_code, 201, response.data)
        negotiation_id = response.data["id"]

        def bid(user, amount):
            return self.post(
                user,
                BID_URL,
                {"negotiation_id": negotiation_id, "amount": amount},
            )

        self.assertEqual(bid(self.buyer, 16000).status_code, 400)
        self.assertEqual(bid(self.other, 16000).status_code, 404)

        for amount in (16000, 17000):
            self.assertEqual(bid(self.seller, 19000).status_code, 201)
            self.assertEqual(bid(self.buyer, amount).status_code, 201)

        self.assertEqual(bid(self.seller, 18000).status_code, 201)
        self.assertEqual(bid(self.buyer, 17500).status_code, 400)

        response = self.post(
            self.buyer,
            f"/api/negotiations/{negotiation_id}/accept/",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "ACCEPTED")

        response = self.post(self.other, BID_URL, start)
        self.assertEqual(response.status_code, 400, response.data)

    def test_read_reject_delist(self):
        listing_id = self.create_listing()
        response = self.post(
            self.buyer,
            BID_URL,
            {"listing_id": listing_id, "amount": 100},
        )
        self.assertEqual(response.status_code, 201, response.data)
        negotiation_id = response.data["id"]

        for url in (
            "/api/listings/",
            f"/api/listings/{listing_id}/",
            "/api/negotiations/",
            f"/api/negotiations/{negotiation_id}/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

        response = self.post(
            self.seller,
            f"/api/negotiations/{negotiation_id}/reject/",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "REJECTED")

        response = self.post(self.seller, f"/api/listings/{listing_id}/delist/")
        self.assertEqual(response.status_code, 200, response.data)


class NegotiationServiceTest(TransactionTestCase):
    def setUp(self):
        self.seller = make_user(11)
        self.buyer = make_user(12)
        self.other_buyer = make_user(13)
        self.listing = Listing.objects.create(
            seller=self.seller,
            category="phone",
            brand="Test Brand",
            model_name="Test Model",
            condition=Listing.Condition.GOOD,
            age_months=12,
            mrp=Decimal("30000.00"),
            asking_price=Decimal("20000.00"),
        )

    def test_expired_offer_cannot_be_accepted(self):
        negotiation = services.place_bid(
            user=self.buyer,
            amount=Decimal("15000.00"),
            listing_id=self.listing.pk,
        )
        Negotiation.objects.filter(pk=negotiation.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError):
            services.respond(self.seller, negotiation.pk, accept=True)

        negotiation.refresh_from_db()
        self.assertEqual(negotiation.status, Negotiation.Status.EXPIRED)
        self.assertIsNone(negotiation.locked_until)

    def test_accepted_price_is_buyer_specific_and_expires(self):
        amount = Decimal("15000.00")
        negotiation = services.place_bid(
            user=self.buyer,
            amount=amount,
            listing_id=self.listing.pk,
        )

        before_acceptance = timezone.now()
        negotiation = services.respond(self.seller, negotiation.pk, accept=True)

        self.assertEqual(negotiation.status, Negotiation.Status.ACCEPTED)
        self.assertGreaterEqual(
            negotiation.locked_until,
            before_acceptance + timedelta(hours=12),
        )
        self.assertLessEqual(
            negotiation.locked_until,
            timezone.now() + timedelta(hours=12),
        )
        self.assertEqual(
            services.get_accepted_price(negotiation.pk, self.buyer),
            amount,
        )
        self.assertIsNone(
            services.get_accepted_price(negotiation.pk, self.other_buyer),
        )

        with self.assertRaises(ValidationError):
            services.place_bid(
                user=self.other_buyer,
                amount=Decimal("16000.00"),
                listing_id=self.listing.pk,
            )

        Negotiation.objects.filter(pk=negotiation.pk).update(
            locked_until=timezone.now() - timedelta(seconds=1),
        )

        self.assertIsNone(
            services.get_accepted_price(negotiation.pk, self.buyer),
        )

        next_negotiation = services.place_bid(
            user=self.other_buyer,
            amount=Decimal("16000.00"),
            listing_id=self.listing.pk,
        )
        self.assertEqual(next_negotiation.status, Negotiation.Status.OPEN)

    @skipUnlessDBFeature("has_select_for_update")
    def test_simultaneous_first_bids_create_one_negotiation_and_one_offer(self):
        start = Barrier(2)
        buyer_id = self.buyer.pk
        listing_id = self.listing.pk

        def submit_bid():
            close_old_connections()
            try:
                buyer = User.objects.get(pk=buyer_id)
                start.wait(timeout=10)

                try:
                    services.place_bid(
                        user=buyer,
                        amount=Decimal("15000.00"),
                        listing_id=listing_id,
                    )
                except ValidationError as exc:
                    return str(exc.detail[0])

                return "created"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(submit_bid)
            second = executor.submit(submit_bid)
            results = [first.result(timeout=30), second.result(timeout=30)]

        self.assertCountEqual(
            results,
            ["created", "Wait for the other person to respond."],
        )
        self.assertEqual(
            Negotiation.objects.filter(
                listing_id=listing_id,
                buyer_id=buyer_id,
            ).count(),
            1,
        )
        self.assertEqual(
            Offer.objects.filter(
                negotiation__listing_id=listing_id,
                negotiation__buyer_id=buyer_id,
            ).count(),
            1,
        )
