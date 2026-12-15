"""
Smoke test for the whole Module-1 flow:
register -> OTP -> login -> profile -> KYC submit -> admin approve -> IsKYCApproved passes.
Run:  python manage.py test apps
"""
import re

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.analytics.models import AdminAuditLog
from apps.authentication.models import User

PW = "Str0ng-Pass-123"


@override_settings(MEDIA_ROOT="/tmp/revocart_test_media", CELERY_TASK_ALWAYS_EAGER=True)
class Module1FlowTest(APITestCase):
    def _register_and_login(self, email="a@test.com", phone="9000000001"):
        r = self.client.post("/api/auth/register/", {"email": email, "phone": phone, "full_name": "A", "password": PW})
        self.assertEqual(r.status_code, 201, r.data)
        # cannot log in before OTP
        r = self.client.post("/api/auth/token/", {"email": email, "password": PW})
        self.assertEqual(r.status_code, 401)
        otp = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        self.assertEqual(self.client.post("/api/auth/verify-otp/", {"email": email, "otp": "000000"}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/verify-otp/", {"email": email, "otp": otp}).status_code, 200)
        r = self.client.post("/api/auth/token/", {"email": email, "password": PW})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("refresh_token", r.cookies)
        self.assertTrue(r.cookies["refresh_token"]["httponly"])
        return r.data["access"]

    def test_full_flow(self):
        access = self._register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        # refresh uses the cookie (client keeps cookies)
        self.assertEqual(self.client.post("/api/auth/token/refresh/").status_code, 200)

        prof = self.client.get("/api/users/profile/")
        self.assertEqual(prof.data["kyc_status"], "NOT_SUBMITTED")
        # seller view blocked until KYC approved
        self.assertEqual(self.client.patch("/api/users/profile/", {"active_view": "SELLER"}).status_code, 400)

        # bad PAN rejected, good Aadhaar masked
        f = lambda: SimpleUploadedFile("id.png", b"\x89PNG fake", content_type="image/png")
        bad = self.client.post("/api/kyc/submit/", {"document_type": "PAN", "document_number": "123", "document_file": f()}, format="multipart")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/kyc/submit/", {"document_type": "AADHAAR", "document_number": "2345 6789 1234", "document_file": f()}, format="multipart")
        self.assertEqual(ok.status_code, 201, ok.data)
        self.assertEqual(ok.data["document_number_masked"], "XXXX-XXXX-1234")
        self.assertNotIn("234567891234", str(ok.data))

        # normal user cannot use admin queue
        self.assertEqual(self.client.get("/api/admin/kyc/queue/").status_code, 403)

        # admin approves
        admin = User.objects.create_superuser("admin@test.com", "9000000099", PW, full_name="Admin", is_active=True)
        self.client.credentials()
        self.client.force_authenticate(admin)
        q = self.client.get("/api/admin/kyc/queue/")
        self.assertEqual(len(q.data), 1)
        r = self.client.post("/api/admin/kyc/queue/", {"kyc_id": q.data[0]["id"], "action": "approve"})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(AdminAuditLog.objects.filter(action="KYC_APPROVE").count(), 1)

        # audit log is append-only
        entry = AdminAuditLog.objects.first()
        with self.assertRaises(PermissionError):
            entry.delete()

        # now seller view works for the user
        user = User.objects.get(email="a@test.com")
        self.assertTrue(user.is_kyc_approved)
        self.client.force_authenticate(user)
        self.assertEqual(self.client.patch("/api/users/profile/", {"active_view": "SELLER"}).status_code, 200)

        # CSV export (Celery eager)
        self.client.force_authenticate(admin)
        with self.captureOnCommitCallbacks(execute=True):  # tests don't commit, so fire on_commit hooks manually
            ex = self.client.post("/api/admin/reports/export/", {"report_type": "USERS"})
        self.assertEqual(ex.status_code, 202)
        st = self.client.get(f"/api/admin/reports/{ex.data['id']}/")
        self.assertEqual(st.data["status"], "DONE")

    def test_reject_needs_note(self):
        admin = User.objects.create_superuser("admin@test.com", "9000000099", PW, full_name="Admin", is_active=True)
        self.client.force_authenticate(admin)
        r = self.client.post("/api/admin/kyc/queue/", {"kyc_id": "11111111-1111-1111-1111-111111111111", "action": "reject"})
        self.assertEqual(r.status_code, 400)


class KYCGateTest(APITestCase):
    """IsKYCApproved must answer 403 + code 'kyc_required' so the frontend can open the KYC modal."""

    def test_gate_blocks_unverified_user(self):
        from rest_framework.exceptions import PermissionDenied
        from rest_framework.test import APIRequestFactory

        from apps.kyc.permissions import IsKYCApproved

        user = User.objects.create_user("g@test.com", "9000000055", PW, full_name="G", is_active=True)
        request = APIRequestFactory().get("/")
        request.user = user
        with self.assertRaises(PermissionDenied) as ctx:
            IsKYCApproved().has_permission(request, None)
        self.assertEqual(ctx.exception.detail["code"], "kyc_required")
