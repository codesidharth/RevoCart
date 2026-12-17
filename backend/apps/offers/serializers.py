from decimal import ROUND_DOWN, Decimal

from rest_framework import serializers

from .models import (
    BrandShortcut,
    CashbackRule,
    CategoryHighlight,
    Coupon,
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


# ---------------------------------------------------------------------------
# Coupons, cashback, referrals
# ---------------------------------------------------------------------------


class CouponValidateInputSerializer(serializers.Serializer):
    """Body of POST /api/offers/coupons/validate/"""

    code = serializers.CharField(max_length=30)
    order_total = money_field(min_value=Decimal("0.01"))


class PublicCouponSerializer(serializers.ModelSerializer):
    """A coupon as shown to customers (no usage counters)."""

    value = money_field()
    max_discount = money_field(allow_null=True)
    min_order_value = money_field()

    class Meta:
        model = Coupon
        fields = ["code", "description", "discount_type", "value", "max_discount", "min_order_value", "ends_at"]


class CashbackRuleSerializer(serializers.ModelSerializer):
    percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=False)
    max_cashback = money_field(allow_null=True)
    min_order_value = money_field()

    class Meta:
        model = CashbackRule
        fields = ["id", "name", "percent", "max_cashback", "min_order_value", "ends_at"]


class ReferralApplyInputSerializer(serializers.Serializer):
    """Body of POST /api/offers/referral/apply/"""

    code = serializers.CharField(max_length=12)


class ReferralStatsSerializer(serializers.Serializer):
    """Response of GET /api/offers/referral/ (also embedded in the wallet summary)."""

    code = serializers.CharField()
    total_referred = serializers.IntegerField()
    rewarded = serializers.IntegerField()
    pending = serializers.IntegerField()
    total_earned = money_field()
    reward_per_referral = money_field()
