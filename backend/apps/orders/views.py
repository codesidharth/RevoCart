from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Cart, CartItem, StockReservation, Order, ReturnRequest, Refund, OrderStatusHistory
from .serializers import (CartSerializer, CartItemSerializer, StockReservationSerializer,
                          OrderSerializer, CheckoutSerializer, ReturnRequestSerializer,
                          RefundSerializer, OrderStatusHistorySerializer)
from .permissions import IsBuyer, IsOrderAdmin
from .services.reservation_service import create_reservation, release, refresh_expired_reservations
from .services.order_service import checkout, transition_order
from .services.payment_service import verify_sandbox_payment


def convert_error(exc):
    if isinstance(exc, DjangoValidationError):
        return ValidationError(getattr(exc, "message_dict", None) or exc.messages)
    return exc


class CartViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated, IsBuyer]

    def list(self, request):
        cart, _ = Cart.objects.get_or_create(buyer=request.user)
        return Response(CartSerializer(cart).data)

    def create(self, request):
        cart, _ = Cart.objects.get_or_create(buyer=request.user)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="items")
    def add_item(self, request):
        cart, _ = Cart.objects.get_or_create(buyer=request.user)
        serializer = CartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.validated_data["product"]
        quantity = serializer.validated_data["quantity"]
        item, created = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": quantity})
        if not created:
            item.quantity += quantity
            item.save(update_fields=["quantity", "updated_at"])
        return Response(CartItemSerializer(item).data, status=201 if created else 200)

    @action(detail=False, methods=["patch", "delete"], url_path=r"items/(?P<item_id>[^/.]+)")
    def update_item(self, request, item_id=None):
        cart = get_object_or_404(Cart, buyer=request.user)
        item = get_object_or_404(CartItem, cart=cart, pk=item_id)
        if request.method == "DELETE":
            item.delete()
            return Response(status=204)
        quantity = request.data.get("quantity")
        if not isinstance(quantity, int) or quantity < 1:
            raise ValidationError({"quantity": "Enter a positive integer."})
        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])
        return Response(CartItemSerializer(item).data)


class ReservationViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated, IsBuyer]

    def create(self, request):
        product_id = request.data.get("product_id")
        quantity = request.data.get("quantity", 1)
        if not isinstance(quantity, int) or quantity < 1:
            raise ValidationError({"quantity": "Enter a positive integer."})
        try:
            reservation = create_reservation(buyer=request.user, product_id=product_id, quantity=quantity)
        except Exception as exc:
            if isinstance(exc, (DjangoValidationError,)):
                raise convert_error(exc)
            raise
        return Response(StockReservationSerializer(reservation).data, status=201)

    def list(self, request):
        refresh_expired_reservations()
        qs = StockReservation.objects.filter(buyer=request.user).select_related("product")
        return Response(StockReservationSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def release(self, request, pk=None):
        reservation = get_object_or_404(StockReservation, pk=pk, buyer=request.user)
        release(reservation)
        return Response({"status": "released"})


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    queryset = Order.objects.all().prefetch_related("items", "payments")

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser or (self.request.user.role == "ADMIN" and self.request.user.is_staff):
            return qs
        return qs.filter(buyer=self.request.user)

    @action(detail=False, methods=["post"])
    def checkout(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = checkout(buyer=request.user, data=serializer.validated_data)
        except DjangoValidationError as exc:
            raise convert_error(exc)
        return Response(OrderSerializer(order).data, status=201)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = self.get_object()
        if order.buyer_id != request.user.id and not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied()
        try:
            order = transition_order(order=order, new_status=Order.Status.CANCELLED,
                                     actor=request.user, note=request.data.get("reason", "Cancelled by user."))
        except DjangoValidationError as exc:
            raise convert_error(exc)
        return Response(OrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def sandbox_verify(self, request, pk=None):
        order = self.get_object()
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied()
        payment = order.payments.order_by("-created_at").first()
        if not payment:
            raise ValidationError("No payment found.")
        payment = verify_sandbox_payment(payment, bool(request.data.get("success", True)))
        if payment.status == payment.Status.SUCCESS:
            transition_order(order=order, new_status=Order.Status.PAID, actor=request.user,
                             note="Sandbox payment verified.")
        return Response({"payment_status": payment.status})


class ReturnRequestViewSet(viewsets.ModelViewSet):
    serializer_class = ReturnRequestSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = ReturnRequest.objects.select_related("order", "buyer")
        if self.request.user.is_staff or self.request.user.is_superuser:
            return qs
        return qs.filter(buyer=self.request.user)

    def perform_create(self, serializer):
        order = serializer.validated_data["order"]
        if order.buyer_id != self.request.user.id or order.status != Order.Status.DELIVERED:
            raise ValidationError("Only the buyer can request a return for a delivered order.")
        serializer.save(buyer=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsOrderAdmin])
    def approve(self, request, pk=None):
        obj = self.get_object()
        if obj.status != ReturnRequest.Status.REQUESTED:
            raise ValidationError("Only requested returns can be approved.")
        obj.status = ReturnRequest.Status.APPROVED
        obj.admin_note = request.data.get("note", "")
        obj.save(update_fields=["status", "admin_note", "updated_at"])
        if obj.order.status == Order.Status.RETURN_REQUESTED:
            transition_order(order=obj.order, new_status=Order.Status.RETURN_APPROVED,
                             actor=request.user, note="Return approved.")
        return Response(ReturnRequestSerializer(obj).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsOrderAdmin])
    def reject(self, request, pk=None):
        obj = self.get_object()
        if obj.status != ReturnRequest.Status.REQUESTED:
            raise ValidationError("Only requested returns can be rejected.")
        obj.status = ReturnRequest.Status.REJECTED
        obj.admin_note = request.data.get("note", "")
        obj.save(update_fields=["status", "admin_note", "updated_at"])
        return Response(ReturnRequestSerializer(obj).data)


class RefundViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RefundSerializer
    permission_classes = [IsAuthenticated, IsOrderAdmin]
    queryset = Refund.objects.select_related("order", "return_request")

    @action(detail=False, methods=["post"])
    def create_for_return(self, request):
        return_id = request.data.get("return_request_id")
        rr = get_object_or_404(ReturnRequest, pk=return_id, status=ReturnRequest.Status.APPROVED)
        refund, created = Refund.objects.get_or_create(return_request=rr, defaults={
            "order": rr.order, "amount": rr.order.total_amount, "reason": request.data.get("reason", "")
        })
        if rr.order.status == Order.Status.RETURN_APPROVED:
            transition_order(order=rr.order, new_status=Order.Status.REFUNDED,
                             actor=request.user, note="Refund record created.")
        return Response(RefundSerializer(refund).data, status=201 if created else 200)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        refund = self.get_object()
        refund.status = Refund.Status.COMPLETED
        refund.provider_reference = request.data.get("provider_reference", "")
        refund.save(update_fields=["status", "provider_reference", "updated_at"])
        return Response(RefundSerializer(refund).data)
