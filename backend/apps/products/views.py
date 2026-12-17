
from decimal import Decimal, InvalidOperation

from django.db import transaction

from django.db.models import Q, Case, When, IntegerField
from django.utils import timezone

from rest_framework import viewsets, status, serializers
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import (
    Category,
    Brand,
    Product,
    ProductImage,
    QualityInspectionTemplate,
    QualityInspectionCheckpoint,
    ProductInspection,
    InspectionResult,
    Wishlist,
    WishlistItem,
    WishlistNotification,
)

from .serializers import (
    CategorySerializer,
    BrandSerializer,
    ProductSerializer,
    ProductImageSerializer,
    QualityInspectionTemplateSerializer,
    QualityInspectionCheckpointSerializer,
    ProductInspectionSerializer,
    InspectionResultSerializer,
    WishlistSerializer,
    WishlistItemSerializer,
    WishlistNotificationSerializer,
)

from .permissions import (
    IsCatalogAdmin,
    IsSuperAdmin,
    IsBuyer,
)

from .filters import ProductFilterBackend
from .services.product_search import search_products


# ============================================================
# PRODUCT PAGINATION
# ============================================================

class ProductPagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 100


# ============================================================
# CATEGORY VIEWSET
# ============================================================

class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsCatalogAdmin]

    def get_queryset(self):
        queryset = Category.objects.all()

        if not (
            self.request.user.is_authenticated
            and self.request.user.is_staff
            and self.request.user.is_superuser
        ):
            queryset = queryset.filter(is_active=True)

        return queryset


# ============================================================
# BRAND VIEWSET
# ============================================================

class BrandViewSet(viewsets.ModelViewSet):
    serializer_class = BrandSerializer
    permission_classes = [IsCatalogAdmin]

    def get_queryset(self):
        queryset = Brand.objects.all()

        if not (
            self.request.user.is_authenticated
            and self.request.user.is_staff
            and self.request.user.is_superuser
        ):
            queryset = queryset.filter(is_active=True)

        return queryset


# ============================================================
# PRODUCT VIEWSET
# ============================================================

class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [IsCatalogAdmin]
    pagination_class = ProductPagination
    filter_backends = [ProductFilterBackend]

    def get_queryset(self):
        queryset = Product.objects.select_related(
            "category",
            "brand",
        ).prefetch_related(
            "images",
            "specifications",
        )

        user = self.request.user

        is_super_admin = (
            user.is_authenticated
            and user.is_staff
            and user.is_superuser
        )

        if not is_super_admin:
            queryset = queryset.filter(
                status=Product.Status.ACTIVE,
                category__is_active=True,
                brand__is_active=True,
            )

        return queryset

    # --------------------------------------------------------
    # PRODUCT COMPARISON
    # GET /api/products/compare/?ids=uuid1,uuid2
    # --------------------------------------------------------

    @action(detail=False, methods=["get"])
    def compare(self, request):
        """Compare between 2 and 4 products."""

        ids = request.query_params.get("ids", "")

        if not ids:
            return Response(
                {"error": "Please provide product IDs."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product_ids = [
            item.strip()
            for item in ids.split(",")
            if item.strip()
        ]

        if len(product_ids) < 2:
            return Response(
                {"error": "Select at least two products."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(product_ids) > 4:
            return Response(
                {"error": "You can compare a maximum of four products."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(set(product_ids)) != len(product_ids):
            return Response(
                {"error": "Duplicate product IDs are not allowed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        products = self.get_queryset().filter(id__in=product_ids)

        if products.count() != len(product_ids):
            return Response(
                {"error": "One or more products were not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = self.get_serializer(products, many=True)

        return Response(serializer.data)

    # --------------------------------------------------------
    # PRODUCT SEARCH
    # GET /api/products/search/?q=Samsung&page=1&page_size=12
    # --------------------------------------------------------

    @action(detail=False, methods=["get"], url_path="search")
    def search(self, request):
        query = request.query_params.get("q", "").strip()
        params = request.query_params

        # Validate numeric and pagination filters
        try:
            min_price = params.get("min_price")
            max_price = params.get("max_price")
            ram_gb = params.get("ram_gb")
            storage_gb = params.get("storage_gb")

            if min_price:
                min_price = Decimal(min_price)

            if max_price:
                max_price = Decimal(max_price)

            if (
                min_price is not None
                and max_price is not None
                and min_price > max_price
            ):
                return Response(
                    {
                        "error": (
                            "Minimum price cannot exceed maximum price."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if ram_gb:
                ram_gb = int(ram_gb)

            if storage_gb:
                storage_gb = int(storage_gb)

            if ram_gb is not None and ram_gb < 0:
                raise ValueError

            if storage_gb is not None and storage_gb < 0:
                raise ValueError

            page_number = int(params.get("page", 1))
            page_size = int(params.get("page_size", 12))

            if (
                page_number < 1
                or page_size < 1
                or page_size > 100
            ):
                raise ValueError

        except (ValueError, InvalidOperation):
            return Response(
                {
                    "error": (
                        "Invalid numeric search or pagination filter."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Try OpenSearch first
        try:
            search_result = search_products(query, params)

        except ValueError as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.get_queryset()

        # ----------------------------------------------------
        # OPENSEARCH SEARCH RESULTS
        # ----------------------------------------------------

        if search_result is not None:
            product_ids = search_result["ids"]

            if not product_ids:
                queryset = queryset.none()

            else:
                ordering = Case(
                    *[
                        When(
                            id=product_id,
                            then=position,
                        )
                        for position, product_id in enumerate(product_ids)
                    ],
                    output_field=IntegerField(),
                )

                queryset = queryset.filter(
                    id__in=product_ids
                ).order_by(ordering)

            serializer = self.get_serializer(
                queryset,
                many=True,
            )

            total = search_result["total"]
            current_page_size = search_result["page_size"]

            return Response({
                "count": total,
                "page": search_result["page"],
                "page_size": current_page_size,
                "total_pages": (
                    total + current_page_size - 1
                ) // current_page_size,
                "results": serializer.data,
            })

        # ----------------------------------------------------
        # POSTGRESQL FALLBACK SEARCH
        # ----------------------------------------------------

        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(sku__icontains=query)
                | Q(model_number__icontains=query)
                | Q(brand__name__icontains=query)
                | Q(category__name__icontains=query)
            )

        if params.get("condition"):
            queryset = queryset.filter(
                condition=params["condition"].upper()
            )

        if params.get("grade"):
            queryset = queryset.filter(
                grade=params["grade"].upper()
            )

        if params.get("brand"):
            queryset = queryset.filter(
                brand__name__icontains=params["brand"]
            )

        if params.get("category"):
            queryset = queryset.filter(
                category__name__icontains=params["category"]
            )

        if min_price is not None:
            queryset = queryset.filter(
                price__gte=min_price
            )

        if max_price is not None:
            queryset = queryset.filter(
                price__lte=max_price
            )

        if ram_gb is not None:
            queryset = queryset.filter(
                specifications__ram_gb=ram_gb
            )

        if storage_gb is not None:
            queryset = queryset.filter(
                specifications__storage_gb=storage_gb
            )

        # Paginate PostgreSQL fallback
        page = self.paginate_queryset(queryset)

        if page is not None:
            serializer = self.get_serializer(
                page,
                many=True,
            )

            return self.get_paginated_response(
                serializer.data
            )

        serializer = self.get_serializer(
            queryset,
            many=True,
        )

        return Response(serializer.data)


# ============================================================
# PRODUCT IMAGE VIEWSET
# ============================================================

class ProductImageViewSet(viewsets.ModelViewSet):
    """
    Manage product images.

    POST   /api/product-images/                 Upload an image
    GET    /api/product-images/                 List images
    PATCH  /api/product-images/{id}/            Update image metadata
    DELETE /api/product-images/{id}/            Delete an image
    POST   /api/product-images/{id}/set_primary/ Make image primary
    """

    serializer_class = ProductImageSerializer
    permission_classes = [IsCatalogAdmin]

    def get_queryset(self):
        queryset = ProductImage.objects.select_related("product")

        if not (
            self.request.user.is_authenticated
            and self.request.user.is_staff
            and self.request.user.is_superuser
        ):
            queryset = queryset.filter(
                product__status=Product.Status.ACTIVE
            )

        return queryset.order_by("product_id", "display_order", "created_at")

    @transaction.atomic
    def perform_create(self, serializer):
        product = serializer.validated_data["product"]
        is_primary = serializer.validated_data.get("is_primary", False)

        existing_images = ProductImage.objects.select_for_update().filter(
            product=product
        )

        # The first uploaded image becomes the primary image automatically.
        if not existing_images.exists():
            is_primary = True

        # A product can have only one primary image.
        if is_primary:
            existing_images.update(is_primary=False)

        serializer.save(is_primary=is_primary)

    @transaction.atomic
    def perform_update(self, serializer):
        image = self.get_object()
        product = image.product
        is_primary = serializer.validated_data.get(
            "is_primary",
            image.is_primary,
        )

        if is_primary:
            ProductImage.objects.select_for_update().filter(
                product=product
            ).exclude(pk=image.pk).update(is_primary=False)

        serializer.save()

    @transaction.atomic
    def perform_destroy(self, instance):
        was_primary = instance.is_primary
        product = instance.product
        instance.delete()

        # If the primary image was deleted, promote the next available image.
        if was_primary:
            next_image = ProductImage.objects.select_for_update().filter(
                product=product
            ).order_by("display_order", "created_at").first()

            if next_image:
                next_image.is_primary = True
                next_image.save(update_fields=["is_primary"])

    @action(detail=True, methods=["post"], url_path="set-primary")
    @transaction.atomic
    def set_primary(self, request, pk=None):
        image = self.get_object()

        ProductImage.objects.select_for_update().filter(
            product=image.product
        ).update(is_primary=False)

        image.is_primary = True
        image.save(update_fields=["is_primary"])

        return Response(
            {
                "message": "Primary image updated successfully.",
                "image_id": str(image.id),
                "product_id": str(image.product_id),
                "is_primary": image.is_primary,
            },
            status=status.HTTP_200_OK,
        )


# ============================================================
# QUALITY INSPECTION TEMPLATE VIEWSET
# ============================================================

class QualityInspectionTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = QualityInspectionTemplateSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        return QualityInspectionTemplate.objects.prefetch_related(
            "checkpoints"
        ).all()


# ============================================================
# QUALITY INSPECTION CHECKPOINT VIEWSET
# ============================================================

class QualityInspectionCheckpointViewSet(viewsets.ModelViewSet):
    serializer_class = QualityInspectionCheckpointSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        return QualityInspectionCheckpoint.objects.select_related(
            "template"
        ).all()


# ============================================================
# PRODUCT INSPECTION VIEWSET
# ============================================================

class ProductInspectionViewSet(viewsets.ModelViewSet):
    serializer_class = ProductInspectionSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        return ProductInspection.objects.select_related(
            "product",
            "template",
            "inspected_by",
            "certified_by",
        ).prefetch_related(
            "results",
            "results__checkpoint",
        ).all()

    def perform_create(self, serializer):
        serializer.save(
            inspected_by=self.request.user
        )

    # --------------------------------------------------------
    # COMPLETE INSPECTION
    # POST /api/inspections/{id}/complete/
    # --------------------------------------------------------

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        inspection = self.get_object()

        if inspection.status != ProductInspection.Status.IN_PROGRESS:
            return Response(
                {
                    "error": (
                        "Only inspections in progress can be completed."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        missing_checkpoints = inspection.template.checkpoints.filter(
            is_mandatory=True
        ).exclude(
            results__inspection=inspection
        )

        if missing_checkpoints.exists():
            return Response(
                {
                    "error": (
                        "All mandatory checkpoints must be evaluated."
                    ),
                    "missing_count": missing_checkpoints.count(),
                    "missing_checkpoints": list(
                        missing_checkpoints.values_list(
                            "code",
                            flat=True,
                        )
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        has_failed_result = inspection.results.filter(
            result=InspectionResult.Result.FAIL
        ).exists()

        inspection.status = (
            ProductInspection.Status.FAILED
            if has_failed_result
            else ProductInspection.Status.COMPLETED
        )

        inspection.completed_at = timezone.now()

        inspection.save(
            update_fields=[
                "status",
                "completed_at",
            ]
        )

        return Response(
            {
                "message": "Inspection evaluation completed.",
                "inspection_id": str(inspection.id),
                "status": inspection.status,
            },
            status=status.HTTP_200_OK,
        )

    # --------------------------------------------------------
    # CERTIFY INSPECTION
    # POST /api/inspections/{id}/certify/
    # --------------------------------------------------------

    @action(detail=True, methods=["post"])
    def certify(self, request, pk=None):
        inspection = self.get_object()

        if inspection.status != ProductInspection.Status.COMPLETED:
            return Response(
                {
                    "error": (
                        "Only successfully completed inspections "
                        "can be certified."
                    ),
                    "current_status": inspection.status,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        inspection.status = ProductInspection.Status.CERTIFIED
        inspection.certified_by = request.user
        inspection.certified_at = timezone.now()

        inspection.save(
            update_fields=[
                "status",
                "certified_by",
                "certified_at",
            ]
        )

        return Response(
            {
                "message": "Product inspection certified successfully.",
                "inspection_id": str(inspection.id),
                "status": inspection.status,
                "certified_by": request.user.email,
            },
            status=status.HTTP_200_OK,
        )


# ============================================================
# INSPECTION RESULT VIEWSET
# ============================================================

class InspectionResultViewSet(viewsets.ModelViewSet):
    serializer_class = InspectionResultSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        queryset = InspectionResult.objects.select_related(
            "inspection",
            "checkpoint",
        )

        inspection_id = self.request.query_params.get("inspection")

        if inspection_id:
            queryset = queryset.filter(
                inspection_id=inspection_id
            )

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()

        inspection_id = self.request.query_params.get(
            "inspection"
        )

        if inspection_id:
            try:
                context["inspection"] = ProductInspection.objects.get(
                    pk=inspection_id
                )

            except ProductInspection.DoesNotExist:
                pass

        return context

    def perform_create(self, serializer):
        inspection = serializer.validated_data.get(
            "inspection",
            self.get_serializer_context().get("inspection"),
        )

        if inspection is None:
            raise serializers.ValidationError(
                {
                    "inspection": "A valid inspection is required."
                }
            )

        serializer.save(
            inspection=inspection
        )


# ============================================================
# WISHLIST VIEWSET
# ============================================================

class WishlistViewSet(viewsets.ViewSet):
    """
    View the logged-in buyer's wishlist.
    GET /api/wishlist/
    """

    permission_classes = [IsBuyer]

    def list(self, request):
        wishlist, created = Wishlist.objects.get_or_create(
            user=request.user
        )

        serializer = WishlistSerializer(wishlist)

        return Response(serializer.data)


# ============================================================
# WISHLIST ITEM VIEWSET
# ============================================================

class WishlistItemViewSet(viewsets.ModelViewSet):
    """
    Add, view and remove products from the buyer's wishlist.

    GET    /api/wishlist/items/
    POST   /api/wishlist/items/
    DELETE /api/wishlist/items/{id}/
    """

    serializer_class = WishlistItemSerializer
    permission_classes = [IsBuyer]

    http_method_names = [
        "get",
        "post",
        "delete",
        "head",
        "options",
    ]

    def get_queryset(self):
        wishlist, created = Wishlist.objects.get_or_create(
            user=self.request.user
        )

        return WishlistItem.objects.filter(
            wishlist=wishlist
        ).select_related(
            "product",
            "product__brand",
            "product__category",
        ).prefetch_related(
            "product__images",
            "product__specifications",
        )

    def perform_create(self, serializer):
        wishlist, created = Wishlist.objects.get_or_create(
            user=self.request.user
        )

        serializer.save(wishlist=wishlist)


# ============================================================
# WISHLIST NOTIFICATION VIEWSET
# ============================================================

class WishlistNotificationViewSet(viewsets.ModelViewSet):
    """
    Buyers can view, mark as read, and delete
    their own wishlist notifications.
    """

    serializer_class = WishlistNotificationSerializer
    permission_classes = [IsBuyer]

    http_method_names = [
        "get",
        "patch",
        "delete",
        "head",
        "options",
    ]

    def get_queryset(self):
        return WishlistNotification.objects.filter(
            user=self.request.user
        ).select_related(
            "wishlist_item",
            "wishlist_item__product",
        ).order_by("-created_at")
