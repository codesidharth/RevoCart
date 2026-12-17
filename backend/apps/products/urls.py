
from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet,
    BrandViewSet,
    ProductViewSet,
    ProductImageViewSet,
    QualityInspectionTemplateViewSet,
    QualityInspectionCheckpointViewSet,
    ProductInspectionViewSet,
    InspectionResultViewSet,
    WishlistViewSet,
    WishlistItemViewSet,
    WishlistNotificationViewSet,
)

router = DefaultRouter()

# ============================================================
# CATEGORY
# ============================================================

router.register(
    r"categories",
    CategoryViewSet,
    basename="category",
)

# ============================================================
# BRAND
# ============================================================

router.register(
    r"brands",
    BrandViewSet,
    basename="brand",
)

# ============================================================
# PRODUCTS
# ============================================================

router.register(
    r"products",
    ProductViewSet,
    basename="product",
)

# ============================================================
# PRODUCT IMAGES
# ============================================================

router.register(
    r"product-images",
    ProductImageViewSet,
    basename="product-image",
)

# ============================================================
# QUALITY CONTROL
# ============================================================

router.register(
    r"qc-templates",
    QualityInspectionTemplateViewSet,
    basename="qc-template",
)

router.register(
    r"qc-checkpoints",
    QualityInspectionCheckpointViewSet,
    basename="qc-checkpoint",
)

router.register(
    r"inspections",
    ProductInspectionViewSet,
    basename="inspection",
)

router.register(
    r"inspection-results",
    InspectionResultViewSet,
    basename="inspection-result",
)

# ============================================================
# WISHLIST
# ============================================================

router.register(
    r"wishlist",
    WishlistViewSet,
    basename="wishlist",
)

router.register(
    r"wishlist/items",
    WishlistItemViewSet,
    basename="wishlist-item",
)
router.register(
    r"wishlist/notifications",
    WishlistNotificationViewSet,
    basename="wishlist-notification",
)

urlpatterns = router.urls
