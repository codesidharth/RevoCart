from decimal import ROUND_DOWN, Decimal

from rest_framework import serializers

from .models import (
    BrandShortcut,
    CategoryHighlight,
    DealOfDay,
    FlashSale,
    HeroBanner,
    TradeInPromo,
)


def money_field(**kwargs):
    """Money as a JSON number (e.g. 38999.0), matching Sidharth's frontend types (price: number)."""
    return serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False, **kwargs)


def percent_off(original: Decimal, price: Decimal) -> int:
    """Whole-number discount badge, rounded DOWN so we never advertise more than the real discount."""
    if not original:
        return 0
    return int(((original - price) / original * 100).quantize(Decimal("1"), rounding=ROUND_DOWN))


# ---------------------------------------------------------------------------
# Homepage section serializers.
# "image" is a DRF ImageField: when the view passes {"request": request} in the context,
# DRF turns "/media/offers/x.png" into "http://localhost:8000/media/offers/x.png" by itself.
# ---------------------------------------------------------------------------


class HeroBannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = HeroBanner
        fields = ["id", "title", "subtitle", "image", "link_url"]


class FlashSaleSerializer(serializers.ModelSerializer):
    original_price = money_field()
    sale_price = money_field()
    discount_percent = serializers.SerializerMethodField()
    remaining_stock = serializers.IntegerField(read_only=True)  # the model @property

    class Meta:
        model = FlashSale
        fields = [
            "id", "title", "product_ref", "image", "original_price", "sale_price",
            "discount_percent", "remaining_stock", "ends_at",
        ]

    def get_discount_percent(self, obj):
        return percent_off(obj.original_price, obj.sale_price)


class DealOfDaySerializer(serializers.ModelSerializer):
    original_price = money_field()
    deal_price = money_field()
    discount_percent = serializers.SerializerMethodField()

    class Meta:
        model = DealOfDay
        fields = [
            "id", "title", "product_ref", "image", "original_price", "deal_price",
            "discount_percent", "ends_at",
        ]

    def get_discount_percent(self, obj):
        return percent_off(obj.original_price, obj.deal_price)


class BrandShortcutSerializer(serializers.ModelSerializer):
    class Meta:
        model = BrandShortcut
        fields = ["id", "name", "image", "link_url"]


class CategoryHighlightSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoryHighlight
        fields = ["id", "name", "tagline", "image", "link_url"]


class TradeInPromoSerializer(serializers.ModelSerializer):
    bonus_amount = money_field()

    class Meta:
        model = TradeInPromo
        fields = ["id", "title", "description", "bonus_amount", "image", "link_url"]
