from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import close_old_connections, connections
from django.test import override_settings, skipUnlessDBFeature
from django.urls import include, path
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase, APITransactionTestCase

from apps.authentication.models import User
from apps.kyc.models import UserKYC

from .models import RepairSlot, RepairTicket, Store


urlpatterns = [path("api/", include("apps.repairs.urls"))]

BOOK_URL = "/api/repairs/book/"


def make_user(number):
    user = User.objects.create_user(
        email=f"user{number}@example.com",
        phone=f"98765432{number:02d}",
        password="TestPass123!",
        full_name=f"Test User {number}",
        is_active=True,
    )
    UserKYC.objects.create(
        user=user,
        document_type=UserKYC.DocType.PAN,
        document_number_masked="XXXXX1234X",
        document_file=f"pan{number}.txt",
        status=UserKYC.Status.APPROVED,
    )
    return user


def booking_payload(store_id, starts_at):
    return {
        "store": str(store_id),
        "device_category": "phone",
        "device_model": "X",
        "issue": "SCREEN",
        "service_mode": "DROP_OFF",
        "slot": starts_at.isoformat(),
    }


@override_settings(ROOT_URLCONF=__name__)
class RepairFlowTest(APITestCase):
    def call(self, user, method, url, data=None):
        self.client.force_authenticate(user)
        if method == "get":
            return self.client.get(url, data)
        return getattr(self.client, method)(url, data or {}, format="json")

    def test_full_flow(self):
        owner = make_user(1)
        customer = make_user(2)
        admin = make_user(3)
        admin.is_staff = True
        admin.is_superuser = True
        admin.save(update_fields=["is_staff", "is_superuser"])

        store = self.call(
            owner,
            "post",
            "/api/partner/stores/",
            {
                "name": "Fix",
                "gstin": "07ABCDE1234F1Z5",
                "address": "CP",
                "pincode": "110001",
                "latitude": 28.6315,
                "longitude": 77.2167,
                "supports_onsite_repair": True,
            },
        )
        self.assertEqual(store.status_code, 201, store.data)

        store_id = store.data["id"]
        nearby_url = "/api/stores/nearby/?lat=28.63&lng=77.22&radius_km=5"

        self.assertEqual(self.call(None, "get", nearby_url).data, [])

        verify = {"store_id": store_id, "approve": True}
        self.assertEqual(
            self.call(owner, "post", "/api/admin/stores/verify/", verify).status_code,
            403,
        )
        self.assertEqual(
            self.call(admin, "post", "/api/admin/stores/verify/", verify).status_code,
            200,
        )
        self.assertEqual(len(self.call(None, "get", nearby_url).data), 1)

        starts_at = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        publish_url = f"/api/partner/stores/{store_id}/slots/"
        available_url = f"/api/stores/{store_id}/slots/"
        slot_payload = {"starts_at": starts_at.isoformat()}

        publish = self.call(owner, "post", publish_url, slot_payload)
        self.assertEqual(publish.status_code, 201, publish.data)

        duplicate = self.call(owner, "post", publish_url, slot_payload)
        self.assertEqual(duplicate.status_code, 400, duplicate.data)
        self.assertEqual(len(self.call(None, "get", available_url).data), 1)

        ticket = self.call(
            customer,
            "post",
            BOOK_URL,
            booking_payload(store_id, starts_at),
        )
        self.assertEqual(ticket.status_code, 201, ticket.data)
        self.assertEqual(self.call(None, "get", available_url).data, [])

        conflict = self.call(
            customer,
            "post",
            BOOK_URL,
            booking_payload(store_id, starts_at),
        )
        self.assertEqual(conflict.status_code, 409, conflict.data)

        ticket_id = ticket.data["id"]
        handoff_code = ticket.data["handoff_code"]
        partner_url = f"/api/partner/repairs/{ticket_id}/"

        def move(**data):
            return self.call(owner, "patch", partner_url, data)

        self.assertEqual(move(status="COMPLETED").status_code, 400)
        self.assertEqual(move(status="DEVICE_RECEIVED").status_code, 200)

        quote = move(status="DIAGNOSED_QUOTE_SHARED", quote_amount=2500)
        self.assertEqual(quote.status_code, 200, quote.data)
        self.assertNotIn("handoff_code", quote.data)

        response = self.call(
            customer,
            "patch",
            f"/api/repairs/{ticket_id}/quote/",
            {"approve": True},
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "IN_REPAIR")

        self.assertEqual(move(status="READY_FOR_PICKUP").status_code, 200)
        self.assertEqual(
            move(status="COMPLETED", handoff_code="000000").status_code,
            400,
        )
        self.assertEqual(
            move(status="COMPLETED", handoff_code=handoff_code).status_code,
            200,
        )

        for user, url in (
            (customer, "/api/repairs/"),
            (owner, "/api/partner/repairs/"),
            (owner, "/api/partner/stores/"),
            (admin, "/api/admin/repairs/"),
            (admin, "/api/admin/stores/verify/"),
        ):
            self.assertEqual(self.call(user, "get", url).status_code, 200, url)

    def test_unpublished_slot_cannot_be_booked(self):
        owner = make_user(11)
        customer = make_user(12)
        store = Store.objects.create(
            owner=owner,
            name="Test Repair Store",
            gstin="07ABCDE1234F1Z5",
            address="New Delhi",
            pincode="110001",
            latitude=28.63,
            longitude=77.22,
            is_verified=True,
            supports_onsite_repair=True,
        )

        response = self.call(
            customer,
            "post",
            BOOK_URL,
            booking_payload(store.pk, timezone.now() + timedelta(days=1)),
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("slot", response.data)
        self.assertFalse(RepairTicket.objects.filter(store=store).exists())


@override_settings(ROOT_URLCONF=__name__)
class RepairBookingConcurrencyTest(APITransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_two_customers_cannot_book_the_same_slot(self):
        owner = make_user(21)
        customers = [make_user(22), make_user(23)]
        store = Store.objects.create(
            owner=owner,
            name="Concurrent Booking Test Store",
            gstin="07ABCDE1234F1Z5",
            address="New Delhi",
            pincode="110001",
            latitude=28.63,
            longitude=77.22,
            is_verified=True,
            supports_onsite_repair=True,
        )
        starts_at = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        RepairSlot.objects.create(store=store, starts_at=starts_at)

        start = Barrier(2)
        payload = booking_payload(store.pk, starts_at)

        def book(customer_id):
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(User.objects.get(pk=customer_id))
                start.wait(timeout=10)
                response = client.post(BOOK_URL, payload, format="json")
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            requests = [executor.submit(book, user.pk) for user in customers]
            statuses = [request.result(timeout=30) for request in requests]

        self.assertCountEqual(statuses, [201, 409])
        self.assertEqual(
            RepairTicket.objects.filter(store=store, slot=starts_at).count(),
            1,
        )
