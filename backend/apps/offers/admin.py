from django.contrib import admin
from django.utils.html import format_html

from .models import (
    BrandShortcut,
    CashbackRule,
    CategoryHighlight,
    Coupon,
    CouponRedemption,
    DealOfDay,
    FlashSale,
    HeroBanner,
    Referral,
    ReferralCode,
    TradeInPromo,
)

# Columns every homepage table shares (from ScheduledModel / HomeSectionItem).
SCHEDULE_COLUMNS = ("is_active", "starts_at", "ends_at", "display_order")


class HomeSectionAdmin(admin.ModelAdmin):
    """Shared admin setup for all 6 homepage tables."""

    list_filter = ("is_active",)
    # Let staff reorder / switch items on-off straight from the list page.
    list_editable = ("is_active", "display_order")
    readonly_fields = ("image_preview", "id", "created_at", "updated_at")
    ordering = ("display_order", "-created_at")

    @admin.display(description="Picture")
    def thumbnail(self, obj):
        """Small picture in the list page."""
        if not obj.image:
            return "-"
        return format_html('<img src="{}" style="height:40px;border-radius:4px">', obj.image.url)

    @admin.display(description="Current picture")
    def image_preview(self, obj):
        """Bigger picture on the edit page."""
        if not obj or not obj.image:
            return "No picture yet"
        return format_html('<img src="{}" style="max-height:160px;border-radius:6px">', obj.image.url)


@admin.register(HeroBanner)
class HeroBannerAdmin(HomeSectionAdmin):
    list_display = ("thumbnail", "title") + SCHEDULE_COLUMNS
    search_fields = ("title", "subtitle")


@admin.register(FlashSale)
class FlashSaleAdmin(HomeSectionAdmin):
    list_display = (
        "thumbnail", "title", "sale_price", "original_price", "sold_count", "stock_limit",
    ) + SCHEDULE_COLUMNS
    search_fields = ("title", "product_ref")
    # sold_count is changed only by checkout (Phase 3), never typed in by hand.
    readonly_fields = HomeSectionAdmin.readonly_fields + ("sold_count",)


@admin.register(DealOfDay)
class DealOfDayAdmin(HomeSectionAdmin):
    list_display = ("thumbnail", "title", "deal_price", "original_price") + SCHEDULE_COLUMNS
    search_fields = ("title", "product_ref")


@admin.register(BrandShortcut)
class BrandShortcutAdmin(HomeSectionAdmin):
    list_display = ("thumbnail", "name") + SCHEDULE_COLUMNS
    search_fields = ("name",)


@admin.register(CategoryHighlight)
class CategoryHighlightAdmin(HomeSectionAdmin):
    list_display = ("thumbnail", "name") + SCHEDULE_COLUMNS
    search_fields = ("name", "tagline")


@admin.register(TradeInPromo)
class TradeInPromoAdmin(HomeSectionAdmin):
    list_display = ("thumbnail", "title", "bonus_amount") + SCHEDULE_COLUMNS
    search_fields = ("title",)


# ---------------------------------------------------------------------------
# Coupons, cashback, referrals
# ---------------------------------------------------------------------------


class ReadOnlyAdminMixin:
    """History tables: staff can look, but never add/edit/delete by hand."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class CouponRedemptionInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = CouponRedemption
    fields = ("user", "order_ref", "discount_amount", "created_at")
    readonly_fields = fields
    extra = 0


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code", "discount_type", "value", "min_order_value", "used_count", "usage_limit",
        "is_public", "is_active", "starts_at", "ends_at",
    )
    list_filter = ("discount_type", "is_active", "is_public")
    search_fields = ("code", "description")
    # used_count only changes through redeem_coupon / release_coupon.
    readonly_fields = ("used_count", "id", "created_at", "updated_at")
    inlines = [CouponRedemptionInline]


@admin.register(CouponRedemption)
class CouponRedemptionAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("coupon", "user", "order_ref", "discount_amount", "created_at")
    search_fields = ("coupon__code", "user__email", "order_ref")


@admin.register(CashbackRule)
class CashbackRuleAdmin(admin.ModelAdmin):
    list_display = ("name", "percent", "max_cashback", "min_order_value", "is_active", "starts_at", "ends_at")
    list_filter = ("is_active",)
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ReferralCode)
class ReferralCodeAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("code", "user", "created_at")
    search_fields = ("code", "user__email")


@admin.register(Referral)
class ReferralAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("referrer", "referred", "status", "reward_amount", "rewarded_at", "created_at")
    list_filter = ("status",)
    search_fields = ("referrer__email", "referred__email")
