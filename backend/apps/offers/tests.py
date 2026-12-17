"""
Module 2 (offers) tests.  Run:  docker compose exec backend python manage.py test apps.offers
"""

import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import BrandShortcut, CategoryHighlight, DealOfDay, FlashSale, HeroBanner, TradeInPromo
from .testing import LOCMEM_CACHE, M2_TEST_URLPATTERNS, png

urlpatterns = M2_TEST_URLPATTERNS  # used via ROOT_URLCONF=__name__ below

TEST_MEDIA = tempfile.mkdtemp(prefix="m2_offers_media_")


def tearDownModule():
    shutil.rmtree(TEST_MEDIA, ignore_errors=True)


def banner(title, **kw):
    return HeroBanner.objects.create(title=title, image=png(), **kw)


def flash_sale(title="iPhone 13", **kw):
    defaults = dict(
        product_ref="p-1", image=png(), original_price=Decimal("49999"), sale_price=Decimal("38999"),
        stock_limit=10, ends_at=timezone.now() + timedelta(hours=3),
    )
    defaults.update(kw)
    return FlashSale.objects.create(title=title, **defaults)


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE, MEDIA_ROOT=TEST_MEDIA)
class HomeLayoutTests(APITestCase):
    url = "/api/home/layout/"

    def setUp(self):
        cache.clear()

    def test_public_and_has_all_nine_sections(self):
        r = self.client.get(self.url)  # no login
        self.assertEqual(r.status_code, 200)
        for key in [
            "hero_banners", "flash_sales", "deals_of_the_day", "brand_shortcuts", "category_highlights",
            "featured_refurbished", "store_map_preview", "trade_in_promo", "customer_reviews",
        ]:
            self.assertIn(key, r.data)
        # Teammates' sections are empty placeholders, never missing.
        self.assertEqual(r.data["featured_refurbished"], [])
        self.assertEqual(r.data["store_map_preview"], [])
        self.assertEqual(r.data["customer_reviews"], [])
        self.assertIsNone(r.data["trade_in_promo"])

    def test_expired_token_does_not_break_public_endpoint(self):
        r = self.client.get(self.url, HTTP_AUTHORIZATION="Bearer expired.or.garbage")
        self.assertEqual(r.status_code, 200)

    def test_only_live_items_are_returned(self):
        now = timezone.now()
        banner("Live now")
        banner("Switched off", is_active=False)
        banner("Starts tomorrow", starts_at=now + timedelta(days=1))
        banner("Already ended", starts_at=now - timedelta(days=2), ends_at=now - timedelta(days=1))
        titles = [b["title"] for b in self.client.get(self.url).data["hero_banners"]]
        self.assertEqual(titles, ["Live now"])

    def test_display_order_is_respected(self):
        banner("Second", display_order=2)
        banner("First", display_order=1)
        titles = [b["title"] for b in self.client.get(self.url).data["hero_banners"]]
        self.assertEqual(titles, ["First", "Second"])

    def test_flash_sale_fields_and_sold_out_hidden(self):
        flash_sale("Available", sold_count=4)
        flash_sale("Sold out", sold_count=10)
        sales = self.client.get(self.url).json()["flash_sales"]  # .json() = what the frontend receives
        self.assertEqual([s["title"] for s in sales], ["Available"])
        s = sales[0]
        self.assertEqual(s["remaining_stock"], 6)
        self.assertEqual(s["discount_percent"], 22)  # (49999-38999)/49999 = 22.0004% -> rounded down to 22
        self.assertIsInstance(s["sale_price"], float)  # money is a JSON number (Sidharth's types)
        self.assertIn("ends_at", s)

    def test_images_are_absolute_urls(self):
        banner("Diwali")
        img = self.client.get(self.url).data["hero_banners"][0]["image"]
        self.assertTrue(img.startswith("http://testserver/media/offers/herobanner/"), img)

    def test_other_sections_and_trade_in_promo(self):
        DealOfDay.objects.create(title="Deal", product_ref="p-2", image=png(),
                                 original_price=Decimal("1000"), deal_price=Decimal("750"))
        BrandShortcut.objects.create(name="Apple", image=png(), link_url="/buy?brand=apple")
        CategoryHighlight.objects.create(name="Phones", image=png(), link_url="/buy?category=phones")
        TradeInPromo.objects.create(title="Trade in", bonus_amount=Decimal("1000"), image=png())
        data = self.client.get(self.url).data
        self.assertEqual(data["deals_of_the_day"][0]["discount_percent"], 25)
        self.assertEqual(data["brand_shortcuts"][0]["name"], "Apple")
        self.assertEqual(data["category_highlights"][0]["name"], "Phones")
        self.assertEqual(data["trade_in_promo"]["bonus_amount"], 1000.0)
        self.assertEqual(data["trade_in_promo"]["link_url"], "/sell")

    def test_second_request_is_served_from_cache_and_saving_clears_it(self):
        banner("Old")
        self.client.get(self.url)  # builds + caches
        with self.assertNumQueries(0):  # cache hit: zero database queries
            r = self.client.get(self.url)
        self.assertEqual([b["title"] for b in r.data["hero_banners"]], ["Old"])

        banner("New", display_order=0)  # post_save signal clears the cache
        titles = [b["title"] for b in self.client.get(self.url).data["hero_banners"]]
        self.assertIn("New", titles)
