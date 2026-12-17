from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.urls import include, path
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import RepairTicket, Store
from .tests import make_user


urlpatterns = [path("api/", include("apps.repairs.urls"))]


@override_settings(ROOT_URLCONF=__name__)
class QuoteReturnTest(APITestCase):
    def setUp(self):
        self.owner = make_user(41)
        self.customer = make_user(42)
        self.outsider = make_user(43)

        store = Store.objects.create(
            owner=self.owner,
            name="Quote Return Test Store",
            gstin="07ABCDE1234F1Z5",
            address="New Delhi",
            pincode="110001",
            latitude=28.63,
            longitude=77.22,
            is_verified=True,
            supports_onsite_repair=True,
        )
        self.ticket = RepairTicket.objects.create(
            customer=self.customer,
            store=store,
            device_category="phone",
            device_model="Test Model",
            issue="SCREEN",
            service_mode="DROP_OFF",
            slot=timezone.now() + timedelta(days=1),
            status=RepairTicket.Status.DIAGNOSED_QUOTE_SHARED,
            quote_amount=Decimal("2500.00"),
        )
        self.quote_url = f"/api/repairs/{self.ticket.pk}/quote/"
        self.partner_url = f"/api/partner/repairs/{self.ticket.pk}/"

    def patch_as(self, user, url, payload):
        self.client.force_authenticate(user)
        return self.client.patch(url, payload, format="json")

    def test_rejected_quote_requires_verified_device_return(self):
        response = self.patch_as(
            self.customer, self.quote_url, {"approve": False}
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIs(response.data["quote_approved"], False)
        self.assertEqual(
            response.data["status"],
            RepairTicket.Status.DIAGNOSED_QUOTE_SHARED,
        )

        response = self.patch_as(
            self.owner,
            self.partner_url,
            {"status": "REJECTED_RETURNED", "handoff_code": "000000"},
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("handoff_code", response.data)

        self.ticket.refresh_from_db()
        self.assertEqual(
            self.ticket.status,
            RepairTicket.Status.DIAGNOSED_QUOTE_SHARED,
        )

        response = self.patch_as(
            self.owner,
            self.partner_url,
            {
                "status": "REJECTED_RETURNED",
                "handoff_code": self.ticket.handoff_code,
            },
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "REJECTED_RETURNED")
        self.assertNotIn("handoff_code", response.data)

        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, RepairTicket.Status.REJECTED_RETURNED)

    def test_partner_cannot_return_device_before_customer_rejects(self):
        response = self.patch_as(
            self.owner,
            self.partner_url,
            {
                "status": "REJECTED_RETURNED",
                "handoff_code": self.ticket.handoff_code,
            },
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_quote_decision_cannot_be_changed_after_rejection(self):
        response = self.patch_as(
            self.customer, self.quote_url, {"approve": False}
        )
        self.assertEqual(response.status_code, 200, response.data)

        response = self.patch_as(
            self.customer, self.quote_url, {"approve": True}
        )
        self.assertEqual(response.status_code, 400, response.data)

        self.ticket.refresh_from_db()
        self.assertIs(self.ticket.quote_approved, False)

    def test_outsider_cannot_decide_or_update_another_users_ticket(self):
        quote_response = self.patch_as(
            self.outsider, self.quote_url, {"approve": True}
        )
        partner_response = self.patch_as(
            self.outsider,
            self.partner_url,
            {"status": "REJECTED_RETURNED"},
        )

        self.assertEqual(quote_response.status_code, 404, quote_response.data)
        self.assertEqual(partner_response.status_code, 404, partner_response.data)

        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.quote_approved)
        self.assertEqual(
            self.ticket.status,
            RepairTicket.Status.DIAGNOSED_QUOTE_SHARED,
        )
