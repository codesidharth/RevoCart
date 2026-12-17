from datetime import timedelta

from django.test import override_settings
from django.urls import include, path
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.kyc.models import UserKYC

from .models import RepairSlot, RepairTicket, Store
from .tests import BOOK_URL, booking_payload, make_user


urlpatterns = [
    path("api/auth/", include("apps.authentication.urls")),
    path("api/admin/kyc/", include("apps.kyc.admin_urls")),
    path("api/", include("apps.repairs.urls")),
]

LOGIN_URL = "/api/auth/token/"
ADMIN_KYC_URL = "/api/admin/kyc/queue/"


@override_settings(
    ROOT_URLCONF=__name__,
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "module5-jwt-integration",
        }
    },
)
class RepairModuleOneIntegrationTest(APITestCase):
    def setUp(self):
        self.owner = make_user(61)
        self.customer = make_user(62)
        self.admin = make_user(63)

        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_staff", "is_superuser"])

        self.submission = UserKYC.objects.get(user=self.customer)
        self.submission.status = UserKYC.Status.PENDING
        self.submission.save(update_fields=["status"])

        self.store = Store.objects.create(
            owner=self.owner,
            name="JWT Integration Repair Store",
            gstin="07ABCDE1234F1Z5",
            address="New Delhi",
            pincode="110001",
            latitude=28.63,
            longitude=77.22,
            supports_onsite_repair=True,
            is_verified=True,
        )
        self.starts_at = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        RepairSlot.objects.create(store=self.store, starts_at=self.starts_at)

    def login(self, user):
        client = APIClient()
        response = client.post(
            LOGIN_URL,
            {"email": user.email, "password": "TestPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}"
        )
        return client

    def test_booking_requires_jwt_and_module_one_kyc_approval(self):
        payload = booking_payload(self.store.pk, self.starts_at)

        anonymous_response = self.client.post(BOOK_URL, payload, format="json")
        self.assertEqual(anonymous_response.status_code, 401)

        customer_client = self.login(self.customer)
        pending_response = customer_client.post(BOOK_URL, payload, format="json")
        self.assertEqual(pending_response.status_code, 403, pending_response.data)
        self.assertEqual(pending_response.data["code"], "kyc_required")
        self.assertFalse(RepairTicket.objects.filter(store=self.store).exists())

        admin_client = self.login(self.admin)
        approval = admin_client.post(
            ADMIN_KYC_URL,
            {"kyc_id": str(self.submission.pk), "action": "approve"},
            format="json",
        )
        self.assertEqual(approval.status_code, 200, approval.data)

        self.submission.refresh_from_db()
        self.assertEqual(self.submission.status, UserKYC.Status.APPROVED)

        booking = customer_client.post(BOOK_URL, payload, format="json")
        self.assertEqual(booking.status_code, 201, booking.data)

        ticket = RepairTicket.objects.get(pk=booking.data["id"])
        self.assertEqual(ticket.customer_id, self.customer.pk)
        self.assertEqual(ticket.store_id, self.store.pk)
        self.assertEqual(ticket.status, RepairTicket.Status.BOOKED)
        self.assertEqual(booking.data["handoff_code"], ticket.handoff_code)

        owner_client = self.login(self.owner)
        partner_tickets = owner_client.get("/api/partner/repairs/")
        self.assertEqual(partner_tickets.status_code, 200, partner_tickets.data)
        self.assertEqual(len(partner_tickets.data), 1)
        self.assertEqual(partner_tickets.data[0]["id"], booking.data["id"])
        self.assertNotIn("handoff_code", partner_tickets.data[0])
