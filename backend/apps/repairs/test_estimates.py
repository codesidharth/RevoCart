from django.test import override_settings
from django.urls import include, path
from rest_framework.test import APITestCase

from .models import RepairTicket


urlpatterns = [
    path("api/", include("apps.repairs.urls")),
]

ESTIMATE_URL = "/api/repairs/estimate/"


@override_settings(ROOT_URLCONF=__name__)
class RepairEstimateTest(APITestCase):
    def test_guest_can_get_screen_estimate(self):
        response = self.client.get(ESTIMATE_URL, {"issue": "SCREEN"})

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            response.data,
            {
                "issue": "SCREEN",
                "currency": "INR",
                "amount_min": 1500,
                "amount_max": 6000,
                "turnaround_days_min": 1,
                "turnaround_days_max": 3,
                "indicative": True,
            },
        )

    def test_all_booking_issues_have_an_estimate(self):
        issues = RepairTicket._meta.get_field("issue").choices

        for issue, _ in issues:
            with self.subTest(issue=issue):
                response = self.client.get(ESTIMATE_URL, {"issue": issue})
                self.assertEqual(response.status_code, 200, response.data)
                self.assertLessEqual(
                    response.data["amount_min"],
                    response.data["amount_max"],
                )
                self.assertLessEqual(
                    response.data["turnaround_days_min"],
                    response.data["turnaround_days_max"],
                )

    def test_missing_or_unsupported_issue_returns_400(self):
        for query in ({}, {"issue": "UNKNOWN"}):
            with self.subTest(query=query):
                response = self.client.get(ESTIMATE_URL, query)
                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("issue", response.data)
