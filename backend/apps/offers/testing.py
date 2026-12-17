"""Small helpers shared by the offers and wallet test suites (not used in production code)."""

import io
import itertools

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import include, path
from PIL import Image

from apps.authentication.models import User
from apps.kyc.models import UserKYC

# Test-only URL list, so the tests work even before Sidharth adds our lines to config/urls.py.
M2_TEST_URLPATTERNS = [
    path("api/home/", include("apps.offers.home_urls")),
    path("api/offers/", include("apps.offers.urls")),
    path("api/wallet/", include("apps.wallet.urls")),
    path("api/admin/", include("apps.wallet.admin_urls")),
]

# Every test class uses an in-memory cache, so tests never touch the real Redis.
LOCMEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "m2-tests"}}

_counter = itertools.count(1)


def png(name="pic.png"):
    """A real (tiny) PNG file, as if uploaded through the admin."""
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "orange").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


def make_user(kyc_approved=False, **extra):
    n = next(_counter)
    user = User.objects.create_user(
        email=extra.pop("email", f"user{n}@test.com"),
        phone=extra.pop("phone", f"8{n:09d}"),
        password=None,  # unusable password: tests use force_authenticate, and skipping hashing is ~50x faster
        full_name=extra.pop("full_name", f"User {n}"),
        is_active=True,
        **extra,
    )
    if kyc_approved:
        UserKYC.objects.create(
            user=user,
            document_type=UserKYC.DocType.PAN,
            document_number_masked="XXXXXX1234",
            document_file=SimpleUploadedFile("doc.pdf", b"%PDF-1.4", content_type="application/pdf"),
            status=UserKYC.Status.APPROVED,
        )
    return user


def make_admin():
    return make_user(is_staff=True, is_superuser=True)
