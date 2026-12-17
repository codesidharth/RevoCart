from rest_framework.routers import DefaultRouter
from .views import CartViewSet, ReservationViewSet, OrderViewSet, ReturnRequestViewSet, RefundViewSet

router = DefaultRouter()
router.register("cart", CartViewSet, basename="order-cart")
router.register("reservations", ReservationViewSet, basename="stock-reservation")
router.register("orders", OrderViewSet, basename="order")
router.register("returns", ReturnRequestViewSet, basename="return-request")
router.register("refunds", RefundViewSet, basename="refund")

urlpatterns = router.urls
from rest_framework.routers import DefaultRouter
from .views import CartViewSet, ReservationViewSet, OrderViewSet, ReturnRequestViewSet, RefundViewSet

router = DefaultRouter()
router.register("cart", CartViewSet, basename="order-cart")
router.register("reservations", ReservationViewSet, basename="stock-reservation")
router.register("orders", OrderViewSet, basename="order")
router.register("returns", ReturnRequestViewSet, basename="return-request")
router.register("refunds", RefundViewSet, basename="refund")

urlpatterns = router.urls
