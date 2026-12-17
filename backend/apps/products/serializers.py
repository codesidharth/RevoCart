
from django.db import transaction
from rest_framework import serializers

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


class CategorySerializer(serializers.ModelSerializer):
    subcategories = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "parent",
            "subcategories",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]

    def get_subcategories(self, obj):
        children = obj.subcategories.filter(is_active=True)
        return CategorySerializer(children, many=True).data

    def validate_parent(self, value):
        if value and self.instance and value.pk == self.instance.pk:
            raise serializers.ValidationError(
                "A category cannot be its own parent."
            )
        return value


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "logo",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]


class ProductSpecificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductSpecification
        fields = [
            "model_name",
            "ram_gb",
            "storage_gb",
            "processor",
            "screen_size",
            "color",
            "operating_system",
            "device_information",
        ]


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = [
            "id",
            "product",
            "image",
            "alt_text",
            "is_primary",
            "display_order",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
        
class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source="category.name",
        read_only=True,
    )
    brand_name = serializers.CharField(
        source="brand.name",
        read_only=True,
    )
    specifications = ProductSpecificationSerializer(required=False)
    images = ProductImageSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "sku",
            "name",
            "slug",
            "description",
            "category",
            "category_name",
            "brand",
            "brand_name",
            "model_number",
            "condition",
            "grade",
            "price",
            "mrp",
            "stock_quantity",
            "warranty_months",
            "status",
            "is_featured",
            "specifications",
            "images",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "slug",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        condition = attrs.get(
            "condition",
            getattr(self.instance, "condition", None),
        )
        grade = attrs.get(
            "grade",
            getattr(self.instance, "grade", None),
        )
        price = attrs.get(
            "price",
            getattr(self.instance, "price", None),
        )
        mrp = attrs.get(
            "mrp",
            getattr(self.instance, "mrp", None),
        )

        if condition == Product.Condition.NEW and grade:
            raise serializers.ValidationError({
                "grade": "New products should not have a cosmetic grade."
            })

        if condition in [
            Product.Condition.REFURBISHED,
            Product.Condition.USED,
        ] and not grade:
            raise serializers.ValidationError({
                "grade": "A grade is required for refurbished and used products."
            })

        if price is not None and mrp is not None and mrp < price:
            raise serializers.ValidationError({
                "mrp": "MRP cannot be lower than the selling price."
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        specification_data = validated_data.pop(
            "specifications",
            None,
        )

        product = Product.objects.create(**validated_data)

        if specification_data:
            ProductSpecification.objects.create(
                product=product,
                **specification_data,
            )

        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        specification_data = validated_data.pop(
            "specifications",
            None,
        )

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()

        if specification_data is not None:
            ProductSpecification.objects.update_or_create(
                product=instance,
                defaults=specification_data,
            )

        return instance


class QualityInspectionCheckpointSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = QualityInspectionCheckpoint
        fields = [
            "id",
            "code",
            "name",
            "description",
            "sequence",
            "is_mandatory",
        ]
        read_only_fields = ["id"]


class QualityInspectionTemplateSerializer(
    serializers.ModelSerializer
):
    checkpoints = QualityInspectionCheckpointSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = QualityInspectionTemplate
        fields = [
            "id",
            "name",
            "description",
            "version",
            "expected_checkpoint_count",
            "is_active",
            "checkpoints",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]



class InspectionResultSerializer(serializers.ModelSerializer):
    checkpoint_name = serializers.CharField(
        source="checkpoint.name",
        read_only=True,
    )
    checkpoint_code = serializers.CharField(
        source="checkpoint.code",
        read_only=True,
    )

    class Meta:
        model = InspectionResult
        fields = [
            "id",
            "inspection",
            "checkpoint",
            "checkpoint_name",
            "checkpoint_code",
            "result",
            "notes",
        ]
        read_only_fields = [
            "id",
            "checkpoint_name",
            "checkpoint_code",
        ]

    def validate(self, attrs):
        inspection = attrs.get(
            "inspection",
            self.instance.inspection if self.instance else None,
        )
        checkpoint = attrs.get(
            "checkpoint",
            self.instance.checkpoint if self.instance else None,
        )

        if not inspection:
            raise serializers.ValidationError({
                "inspection": "A valid inspection is required."
            })

        if not checkpoint:
            raise serializers.ValidationError({
                "checkpoint": "A checkpoint is required."
            })

        if inspection.status != ProductInspection.Status.IN_PROGRESS:
            raise serializers.ValidationError(
                "Results can only be recorded for inspections in progress."
            )

        if checkpoint.template_id != inspection.template_id:
            raise serializers.ValidationError({
                "checkpoint": "This checkpoint does not belong to the inspection template."
            })

        duplicate = InspectionResult.objects.filter(
            inspection=inspection,
            checkpoint=checkpoint,
        )

        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)

        if duplicate.exists():
            raise serializers.ValidationError({
                "checkpoint": "A result already exists for this checkpoint."
            })

        return attrs



class ProductInspectionSerializer(serializers.ModelSerializer):
    results = InspectionResultSerializer(many=True, read_only=True)
    product_name = serializers.CharField(
        source="product.name",
        read_only=True,
    )
    template_name = serializers.CharField(
        source="template.name",
        read_only=True,
    )
    inspected_by_name = serializers.CharField(
        source="inspected_by.full_name",
        read_only=True,
    )
    certified_by_name = serializers.CharField(
        source="certified_by.full_name",
        read_only=True,
    )

    class Meta:
        model = ProductInspection
        fields = [
            "id",
            "product",
            "product_name",
            "template",
            "template_name",
            "inspected_by",
            "inspected_by_name",
            "certified_by",
            "certified_by_name",
            "status",
            "inspection_notes",
            "results",
            "completed_at",
            "certified_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "inspected_by",
            "certified_by",
            "status",
            "completed_at",
            "certified_at",
            "created_at",
        ]


# ============================================================
# WISHLIST SERIALIZERS
# ============================================================

class WishlistItemSerializer(serializers.ModelSerializer):
    product_details = ProductSerializer(
        source="product",
        read_only=True,
    )

    product_id = serializers.UUIDField(
        write_only=True,
    )

    class Meta:
        model = WishlistItem
        fields = [
            "id",
            "product_id",
            "product_details",
            "added_at",
        ]
        read_only_fields = [
            "id",
            "product_details",
            "added_at",
        ]

    def validate_product_id(self, value):
        try:
            product = Product.objects.get(
                id=value,
                status=Product.Status.ACTIVE,
            )
        except Product.DoesNotExist:
            raise serializers.ValidationError(
                "Product does not exist or is not available."
            )

        return value

    def create(self, validated_data):
        product_id = validated_data.pop("product_id")

        wishlist = validated_data.pop("wishlist")

        product = Product.objects.get(
            id=product_id,
            status=Product.Status.ACTIVE,
        )

        item, created = WishlistItem.objects.get_or_create(
            wishlist=wishlist,
            product=product,
        )

        if not created:
            raise serializers.ValidationError(
                "This product is already in your wishlist."
            )

        return item


class WishlistSerializer(serializers.ModelSerializer):
    items = WishlistItemSerializer(
        many=True,
        read_only=True,
    )

    item_count = serializers.IntegerField(
        source="items.count",
        read_only=True,
    )

    class Meta:
        model = Wishlist
        fields = [
            "id",
            "items",
            "item_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


# ============================================================
# WISHLIST NOTIFICATION SERIALIZER
# ============================================================

class WishlistNotificationSerializer(serializers.ModelSerializer):

    class Meta:
        model = WishlistNotification
        fields = [
            "id",
            "notification_type",
            "title",
            "message",
            "previous_price",
            "new_price",
            "is_read",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "notification_type",
            "title",
            "message",
            "previous_price",
            "new_price",
            "created_at",
        ]


# ============================================================
# PRODUCT STOCK UPDATE SERIALIZER
# ============================================================

class ProductStockUpdateSerializer(serializers.Serializer):
    stock_quantity = serializers.IntegerField(
        min_value=0,
        required=True,
    )

    def validate_stock_quantity(self, value):
        return value
