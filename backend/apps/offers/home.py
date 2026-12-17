"""
Homepage layout: builds the JSON for GET /api/home/layout/ and caches it in Redis.

Cache design
- Key = "home:layout:<version>:<host>". The host is in the key because image URLs are absolute
  (http://<host>/media/...), so two hosts must not share one cached copy.
- Lifetime 60 s: a banner whose starts_at passes triggers no save, so a short lifetime is what
  makes scheduled items appear/disappear on time without anyone touching the admin.
- Staff save/delete -> signals.py calls invalidate_home_layout(), which changes <version>.
  Every old key is then simply never read again and expires by itself. (This works with both
  Redis and the in-memory test cache; deleting keys by pattern would only work on Redis.)
- If Redis is down we log a warning and build from the database: the homepage still loads.
"""

import logging
import uuid

from django.core.cache import cache
from django.db.models import F
from django.utils import timezone

from .models import BrandShortcut, CategoryHighlight, DealOfDay, FlashSale, HeroBanner, TradeInPromo
from .serializers import (
    BrandShortcutSerializer,
    CategoryHighlightSerializer,
    DealOfDaySerializer,
    FlashSaleSerializer,
    HeroBannerSerializer,
    TradeInPromoSerializer,
)

logger = logging.getLogger(__name__)

HOME_CACHE_TTL = 60  # seconds
VERSION_KEY = "home:layout:version"

# How many items each section returns (homepage cards, not a full catalogue).
LIMITS = {
    "hero_banners": 5,
    "flash_sales": 10,
    "deals_of_the_day": 10,
    "brand_shortcuts": 12,
    "category_highlights": 8,
}


def build_home_layout(request) -> dict:
    """Read all 9 sections straight from the database (6 small queries, no N+1)."""
    ctx = {"request": request}
    flash_sales = FlashSale.objects.live().filter(sold_count__lt=F("stock_limit"))  # hide sold-out
    promo = TradeInPromo.objects.live().first()

    return {
        "hero_banners": HeroBannerSerializer(
            HeroBanner.objects.live()[: LIMITS["hero_banners"]], many=True, context=ctx
        ).data,
        "flash_sales": FlashSaleSerializer(
            flash_sales[: LIMITS["flash_sales"]], many=True, context=ctx
        ).data,
        "deals_of_the_day": DealOfDaySerializer(
            DealOfDay.objects.live()[: LIMITS["deals_of_the_day"]], many=True, context=ctx
        ).data,
        "brand_shortcuts": BrandShortcutSerializer(
            BrandShortcut.objects.live()[: LIMITS["brand_shortcuts"]], many=True, context=ctx
        ).data,
        "category_highlights": CategoryHighlightSerializer(
            CategoryHighlight.objects.live()[: LIMITS["category_highlights"]], many=True, context=ctx
        ).data,
        # Owned by teammates - empty until their models exist (frontend can already render them):
        "featured_refurbished": [],  # Bhavesh (M3) products
        "store_map_preview": [],  # Sumit (M5) stores
        "customer_reviews": [],  # no owner in the playbook yet
        "trade_in_promo": TradeInPromoSerializer(promo, context=ctx).data if promo else None,
        "generated_at": timezone.now().isoformat(),
    }


def _cache_key(request) -> str:
    version = cache.get(VERSION_KEY)
    if version is None:
        version = uuid.uuid4().hex
        cache.set(VERSION_KEY, version, None)  # None = never expires
    return f"home:layout:{version}:{request.get_host()}"


def get_home_layout(request) -> dict:
    """Cached version of build_home_layout()."""
    try:
        key = _cache_key(request)
        data = cache.get(key)
    except Exception:  # Redis down / unreachable
        logger.warning("Home layout cache unavailable; serving from the database.", exc_info=True)
        return build_home_layout(request)

    if data is None:
        data = build_home_layout(request)
        try:
            cache.set(key, data, HOME_CACHE_TTL)
        except Exception:
            logger.warning("Could not store home layout in cache.", exc_info=True)
    return data


def invalidate_home_layout():
    """Called when staff change any homepage item: next request rebuilds from the database."""
    try:
        cache.set(VERSION_KEY, uuid.uuid4().hex, None)
    except Exception:
        logger.warning("Could not invalidate home layout cache.", exc_info=True)
