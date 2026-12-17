"""
Module 2 (offers) tests.  Run:  docker compose exec backend python manage.py test apps.offers
"""

import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from . import services
from .errors import CouponError, FlashSaleError, ReferralError
from .models import (
    BrandShortcut, CashbackRule, CategoryHighlight, Coupon, CouponRedemption, DealOfDay, FlashSale,
    HeroBanner, Referral, TradeInPromo,
)
from .testing import LOCMEM_CACHE, M2_TEST_URLPATTERNS, make_user, png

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


def coupon(code="DIWALI10", **kw):
    defaults = dict(discount_type=Coupon.DiscountType.PERCENT, value=Decimal("10"))
    defaults.update(kw)
    return Coupon.objects.create(code=code, **defaults)


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE, MEDIA_ROOT=TEST_MEDIA)
class CouponServiceTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_percent_discount_with_cap_and_flat_discount(self):
        coupon("PCT", value=Decimal("10"), max_discount=Decimal("500"))
        coupon("FLAT", discount_type=Coupon.DiscountType.FLAT, value=Decimal("300"))
        self.assertEqual(services.validate_coupon(self.user, "pct", 2000).discount, Decimal("200.00"))
        self.assertEqual(services.validate_coupon(self.user, "pct", 20000).discount, Decimal("500.00"))  # capped
        self.assertEqual(services.validate_coupon(self.user, "FLAT", 1000).final_total, Decimal("700.00"))
        self.assertEqual(services.validate_coupon(self.user, "FLAT", 200).discount, Decimal("200.00"))  # <= total

    def test_code_is_saved_uppercase(self):
        self.assertEqual(coupon("  diwali10 ").code, "DIWALI10")

    def test_rule_failures_have_clear_codes(self):
        now = timezone.now()
        coupon("OFF", is_active=False)
        coupon("SOON", starts_at=now + timedelta(days=1))
        coupon("OLD", starts_at=now - timedelta(days=2), ends_at=now - timedelta(days=1))
        coupon("BIG", min_order_value=Decimal("5000"))
        coupon("GONE", usage_limit=1, used_count=1)
        for code, expected in [
            ("OFF", "coupon_inactive"), ("SOON", "coupon_not_started"), ("OLD", "coupon_expired"),
            ("BIG", "min_order_not_met"), ("GONE", "coupon_exhausted"), ("NOPE", "coupon_not_found"),
        ]:
            with self.assertRaises(CouponError) as ctx:
                services.validate_coupon(self.user, code, 1000)
            self.assertEqual(ctx.exception.code, expected, code)

    def test_redeem_counts_use_and_enforces_per_user_limit(self):
        c = coupon(per_user_limit=1)
        self.assertEqual(services.redeem_coupon(self.user, "DIWALI10", 1000, "order-1"), Decimal("100.00"))
        c.refresh_from_db()
        self.assertEqual(c.used_count, 1)
        with self.assertRaises(CouponError) as ctx:
            services.redeem_coupon(self.user, "DIWALI10", 1000, "order-2")
        self.assertEqual(ctx.exception.code, "coupon_already_used")
        # someone else can still use it
        services.redeem_coupon(make_user(), "DIWALI10", 1000, "order-3")

    def test_same_order_cannot_use_coupon_twice(self):
        coupon(per_user_limit=5)
        services.redeem_coupon(self.user, "DIWALI10", 1000, "order-1")
        with self.assertRaises(CouponError) as ctx:
            services.redeem_coupon(self.user, "DIWALI10", 1000, "order-1")
        self.assertEqual(ctx.exception.code, "coupon_already_applied")

    def test_release_coupon_gives_the_use_back(self):
        c = coupon(usage_limit=1)
        services.redeem_coupon(self.user, "DIWALI10", 1000, "order-1")
        self.assertEqual(services.release_coupon("order-1"), 1)
        c.refresh_from_db()
        self.assertEqual(c.used_count, 0)
        self.assertFalse(CouponRedemption.objects.exists())
        services.redeem_coupon(self.user, "DIWALI10", 1000, "order-2")  # usable again

    def test_database_refuses_bad_coupons(self):
        for bad in [dict(value=Decimal("0")), dict(value=Decimal("150")),
                    dict(usage_limit=1, used_count=2), dict(per_user_limit=0)]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                coupon("BAD", **bad)


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE, MEDIA_ROOT=TEST_MEDIA)
class FlashSaleServiceTests(TestCase):
    def test_purchase_counts_and_stops_at_stock_limit(self):
        sale = flash_sale(stock_limit=3)
        self.assertEqual(services.record_flash_sale_purchase(sale.pk, 2).sold_count, 2)
        with self.assertRaises(FlashSaleError) as ctx:
            services.record_flash_sale_purchase(sale.pk, 2)  # only 1 left
        self.assertEqual(ctx.exception.code, "flash_sale_sold_out")
        services.record_flash_sale_purchase(sale.pk, 1)
        services.release_flash_sale_purchase(sale.pk, 1)  # order cancelled
        sale.refresh_from_db()
        self.assertEqual(sale.sold_count, 2)

    def test_ended_sale_cannot_be_bought(self):
        now = timezone.now()
        sale = flash_sale(starts_at=now - timedelta(hours=3), ends_at=now - timedelta(hours=1))
        with self.assertRaises(FlashSaleError) as ctx:
            services.record_flash_sale_purchase(sale.pk)
        self.assertEqual(ctx.exception.code, "flash_sale_ended")


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE, MEDIA_ROOT=TEST_MEDIA)
class CashbackAndReferralServiceTests(TestCase):
    def test_best_cashback_picks_highest_amount(self):
        CashbackRule.objects.create(name="5% capped", percent=Decimal("5"), max_cashback=Decimal("100"))
        CashbackRule.objects.create(name="2% uncapped", percent=Decimal("2"))
        CashbackRule.objects.create(name="big orders", percent=Decimal("50"), min_order_value=Decimal("99999"))
        rule, amount = services.best_cashback(10000)  # 5% -> 500 capped to 100; 2% -> 200
        self.assertEqual((rule.name, amount), ("2% uncapped", Decimal("200.00")))
        self.assertEqual(services.best_cashback(1000)[1], Decimal("50.00"))  # 5% of 1000
        CashbackRule.objects.all().delete()
        self.assertEqual(services.best_cashback(1000), (None, Decimal("0.00")))

    def test_referral_code_is_stable_and_readable(self):
        user = make_user()
        code = services.get_or_create_referral_code(user).code
        self.assertEqual(len(code), 8)
        self.assertTrue(set(code) <= set(services.REFERRAL_ALPHABET))
        self.assertEqual(services.get_or_create_referral_code(user).code, code)

    def test_apply_referral_rules(self):
        friend, newbie = make_user(), make_user()
        code = services.get_or_create_referral_code(friend).code
        with self.assertRaises(ReferralError) as ctx:
            services.apply_referral_code(friend, code)
        self.assertEqual(ctx.exception.code, "referral_self")

        referral = services.apply_referral_code(newbie, code.lower())
        self.assertEqual((referral.referrer, referral.status), (friend, Referral.Status.PENDING))
        with self.assertRaises(ReferralError) as ctx:
            services.apply_referral_code(newbie, code)
        self.assertEqual(ctx.exception.code, "referral_already_applied")

        old = make_user()
        old.date_joined = timezone.now() - timedelta(days=30)
        old.save()
        with self.assertRaises(ReferralError) as ctx:
            services.apply_referral_code(old, code)
        self.assertEqual(ctx.exception.code, "referral_window_closed")


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE, MEDIA_ROOT=TEST_MEDIA)
class OffersApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user()

    def test_validate_endpoint_needs_login_and_previews_without_using(self):
        coupon()
        body = {"code": "diwali10", "order_total": 2000}
        self.assertEqual(self.client.post("/api/offers/coupons/validate/", body).status_code, 401)
        self.client.force_authenticate(self.user)
        r = self.client.post("/api/offers/coupons/validate/", body, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"valid": True, "code": "DIWALI10", "discount": 200.0,
                                    "final_total": 1800.0, "message": "Coupon applied: you save Rs 200.00."})
        self.assertEqual(Coupon.objects.get().used_count, 0)  # preview used nothing

        r = self.client.post("/api/offers/coupons/validate/", {"code": "NOPE", "order_total": 2000}, format="json")
        self.assertEqual((r.status_code, r.json()["valid"], r.json()["error_code"]), (200, False, "coupon_not_found"))
        r = self.client.post("/api/offers/coupons/validate/", {"code": "X", "order_total": -5}, format="json")
        self.assertEqual(r.status_code, 400)  # bad input

    def test_active_offers_is_public_and_shows_only_public_live_coupons(self):
        coupon("PUBLIC1", is_public=True)
        coupon("SECRET")
        CashbackRule.objects.create(name="Festive", percent=Decimal("5"))
        r = self.client.get("/api/offers/active/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([c["code"] for c in r.json()["promo_codes"]], ["PUBLIC1"])
        self.assertEqual(r.json()["cashback_rules"][0]["percent"], 5.0)

    def test_referral_endpoints(self):
        friend = make_user()
        self.client.force_authenticate(friend)
        r = self.client.get("/api/offers/referral/")
        self.assertEqual(r.status_code, 200)
        code = r.json()["code"]
        self.assertEqual(r.json()["reward_per_referral"], 100.0)

        self.client.force_authenticate(self.user)
        r = self.client.post("/api/offers/referral/apply/", {"code": code}, format="json")
        self.assertEqual(r.status_code, 201)
        r = self.client.post("/api/offers/referral/apply/", {"code": code}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (400, "referral_already_applied"))
        r = self.client.post("/api/offers/referral/apply/", {"code": "ZZZZZZZZ"}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (404, "referral_code_invalid"))

        self.client.force_authenticate(friend)
        self.assertEqual(self.client.get("/api/offers/referral/").json()["pending"], 1)
