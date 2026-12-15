from django.contrib import admin
from django.utils.html import format_html

from .models import (
    BrandShortcut,
    CategoryHighlight,
    DealOfDay,
    FlashSale,
    HeroBanner,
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
