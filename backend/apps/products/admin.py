
from django.contrib import admin

from .models import (
    Category,
    Brand,
    Product,
    ProductSpecification,
    ProductImage,
    QualityInspectionTemplate,
    QualityInspectionCheckpoint,
    ProductInspection,
    InspectionResult,
    Wishlist,
    WishlistItem,
    WishlistNotification,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "is_active", "created_at")
    search_fields = ("name", "slug")
    list_filter = ("is_active",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    search_fields = ("name", "slug")
    list_filter = ("is_active",)


class ProductSpecificationInline(admin.StackedInline):
    model = ProductSpecification
    extra = 0
    max_num = 1


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "sku",
        "brand",
        "category",
        "condition",
        "grade",
        "price",
        "stock_quantity",
        "status",
    )
    list_filter = (
        "condition",
        "grade",
        "status",
        "brand",
        "category",
    )
    search_fields = ("name", "sku", "model_number")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [
        ProductSpecificationInline,
        ProductImageInline,
    ]


@admin.register(ProductSpecification)
class ProductSpecificationAdmin(admin.ModelAdmin):
    list_display = ("product", "model_name", "ram_gb", "storage_gb")
    search_fields = ("product__name", "model_name")


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "is_primary", "display_order", "created_at")
    list_filter = ("is_primary",)
    search_fields = ("product__name",)


class QualityInspectionCheckpointInline(admin.TabularInline):
    model = QualityInspectionCheckpoint
    extra = 1


@admin.register(QualityInspectionTemplate)
class QualityInspectionTemplateAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "version",
        "expected_checkpoint_count",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("name",)
    inlines = [QualityInspectionCheckpointInline]


@admin.register(QualityInspectionCheckpoint)
class QualityInspectionCheckpointAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "template",
        "code",
        "sequence",
        "is_mandatory",
    )
    list_filter = ("template", "is_mandatory")
    search_fields = ("name", "code")


class InspectionResultInline(admin.TabularInline):
    model = InspectionResult
    extra = 0


@admin.register(ProductInspection)
class ProductInspectionAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "template",
        "inspected_by",
        "status",
        "completed_at",
        "certified_at",
    )
    list_filter = ("status", "template")
    search_fields = ("product__name",)
    inlines = [InspectionResultInline]


@admin.register(InspectionResult)
class InspectionResultAdmin(admin.ModelAdmin):
    list_display = ("inspection", "checkpoint", "result")
    list_filter = ("result",)
    search_fields = ("checkpoint__name",)


class WishlistItemInline(admin.TabularInline):
    model = WishlistItem
    extra = 0


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at", "updated_at")
    search_fields = ("user__email",)
    inlines = [WishlistItemInline]


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("wishlist", "product", "added_at")
    search_fields = ("product__name", "wishlist__user__email")


@admin.register(WishlistNotification)
class WishlistNotificationAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "notification_type",
        "title",
        "is_read",
        "created_at",
    )
    list_filter = ("notification_type", "is_read")
    search_fields = ("user__email", "title")
    readonly_fields = ("created_at",)
