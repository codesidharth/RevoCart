from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Listing
from .tests import LISTING_URL, PHOTO_FIELDS, make_listing_payload, make_user


@override_settings(ROOT_URLCONF="apps.negotiations.tests")
class ListingUploadTest(APITestCase):
    def setUp(self):
        media_root = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=media_root))

        self.seller = make_user(21)
        self.client.force_authenticate(self.seller)

    def test_four_photos_are_accepted_and_serial_photo_stays_private(self):
        payload = make_listing_payload()
        payload["variant"] = "128 GB"
        payload["imei"] = "490154203237518"
        expected_serial_photo = payload["photo_imei"].read()
        payload["photo_imei"].seek(0)

        response = self.client.post(LISTING_URL, payload, format="multipart")

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["variant"], "128 GB")

        listing = Listing.objects.get(pk=response.data["id"])
        self.assertEqual(listing.imei, "490154203237518")
        self.assertEqual(bytes(listing.serial_photo), expected_serial_photo)
        self.assertFalse(listing.photo_imei)

        for field_name in ("photo_front", "photo_back", "photo_sides"):
            photo = getattr(listing, field_name)
            self.assertTrue(photo.storage.exists(photo.name))

        detail = self.client.get(f"/api/listings/{listing.pk}/")
        self.assertEqual(detail.status_code, 200, detail.data)

        for data in (response.data, detail.data):
            self.assertNotIn("imei", data)
            self.assertNotIn("photo_imei", data)
            self.assertNotIn("serial_photo", data)

    def test_each_listing_photo_is_required(self):
        for field_name in PHOTO_FIELDS:
            with self.subTest(missing_photo=field_name):
                payload = make_listing_payload()
                del payload[field_name]

                response = self.client.post(
                    LISTING_URL,
                    payload,
                    format="multipart",
                )

                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn(field_name, response.data)

        self.assertFalse(Listing.objects.filter(seller=self.seller).exists())

    def test_invalid_imei_checksum_is_rejected(self):
        payload = make_listing_payload()
        payload["imei"] = "490154203237519"

        response = self.client.post(LISTING_URL, payload, format="multipart")

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("imei", response.data)
        self.assertFalse(Listing.objects.filter(seller=self.seller).exists())

    def test_text_file_disguised_as_photo_is_rejected(self):
        payload = make_listing_payload()
        payload["photo_imei"] = SimpleUploadedFile(
            "serial.png",
            b"This is a text file.",
            content_type="image/png",
        )

        response = self.client.post(LISTING_URL, payload, format="multipart")

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("photo_imei", response.data)
        self.assertFalse(Listing.objects.filter(seller=self.seller).exists())
