from tempfile import TemporaryDirectory

from django.test import override_settings
from django.urls import include, path
from rest_framework.test import APIClient, APITestCase

from apps.kyc.models import UserKYC

from .models import Listing
from .tests import LISTING_URL, make_listing_payload, make_user


urlpatterns = [
    path("api/auth/", include("apps.authentication.urls")),
    path("api/admin/kyc/", include("apps.kyc.admin_urls")),
    path("api/", include("apps.negotiations.urls")),
]

LOGIN_URL = "/api/auth/token/"
ADMIN_KYC_URL = "/api/admin/kyc/queue/"
TEST_PASSWORD = "Str0ng-Pass-123"


@override_settings(
    ROOT_URLCONF=__name__,
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "module4-jwt-integration",
        }
    },
)
class ModuleOneIntegrationTest(APITestCase):
    def setUp(self):
        media_root = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=media_root))

        self.seller = make_user(51, verified=False)
        self.admin = make_user(52, verified=False)
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_staff", "is_superuser"])

        self.submission = UserKYC.objects.create(
            user=self.seller,
            document_type=UserKYC.DocType.PAN,
            document_number_masked="XXXXX1234X",
            document_file="test-document.png",
            status=UserKYC.Status.PENDING,
        )

    def login(self, user):
        client = APIClient()
        response = client.post(
            LOGIN_URL,
            {"email": user.email, "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}"
        )
        return client

    def test_listing_requires_jwt_and_module_one_kyc_approval(self):
        anonymous = self.client.post(LISTING_URL, {}, format="json")
        self.assertEqual(anonymous.status_code, 401, anonymous.data)

        seller_client = self.login(self.seller)
        pending = seller_client.post(LISTING_URL, {}, format="json")
        self.assertEqual(pending.status_code, 403, pending.data)
        self.assertEqual(pending.data["code"], "kyc_required")

        admin_client = self.login(self.admin)
        approval = admin_client.post(
            ADMIN_KYC_URL,
            {"kyc_id": str(self.submission.pk), "action": "approve"},
            format="json",
        )
        self.assertEqual(approval.status_code, 200, approval.data)

        self.submission.refresh_from_db()
        self.assertEqual(self.submission.status, UserKYC.Status.APPROVED)

        created = seller_client.post(
            LISTING_URL,
            make_listing_payload(),
            format="multipart",
        )
        self.assertEqual(created.status_code, 201, created.data)

        listing = Listing.objects.get(pk=created.data["id"])
        self.assertEqual(listing.seller_id, self.seller.pk)
        self.assertTrue(listing.serial_photo)
        self.assertNotIn("photo_imei", created.data)
        self.assertNotIn("serial_photo", created.data)
