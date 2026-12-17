from rest_framework import serializers
from django.utils import timezone
from apps.products.models import Product
from .models import Cart, CartItem, StockReservation, Order, OrderItem, Payment, ReturnRequest, Refund, OrderStatusHistory


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit_price = serializers.DecimalField(source="product.price", max_digits=12, decimal_places=2, read_only=True)
    line_total = serializers.SerializerMethodField()
    product_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = CartItem
        fields = ["id", "product_id", "product_name", "quantity", "unit_price", "line_total", "added_at"]
        read_only_fields = ["id", "added_at"]

    def get_line_total(self, obj):
        return obj.product.price * obj.quantity

    def validate(self, attrs):
        product_id = attrs.get("product_id")
        product = Product.objects.filter(pk=product_id, status=Product.Status.ACTIVE).first()
        if not product:
            raise serializers.ValidationError({"product_id": "Product is unavailable."})
        attrs["product"] = product
        return attrs


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    class Meta:
        model = Cart
        fields = ["id", "items", "created_at", "updated_at"]


class StockReservationSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = StockReservation
        fields = ["id", "product", "product_name", "quantity", "status", "expires_at", "created_at"]
        read_only_fields = fields


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_name", "sku", "unit_price", "quantity", "line_total"]
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["id", "method", "status", "amount", "provider_reference", "created_at"]
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    class Meta:
        model = Order
        fields = ["id", "order_number", "status", "payment_method", "subtotal", "discount_amount",
                  "trade_in_reference", "trade_in_discount", "pickup_partner_reference", "pickup_location",
                  "shipping_name", "shipping_phone", "shipping_address", "shipping_city", "shipping_state",
                  "shipping_postal_code", "notes", "total_amount", "items", "payments", "placed_at", "updated_at"]
        read_only_fields = ["id", "order_number", "status", "subtotal", "total_amount", "placed_at", "updated_at"]


class CheckoutSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices)
    shipping_name = serializers.CharField(max_length=150)
    shipping_phone = serializers.CharField(max_length=20)
    shipping_address = serializers.CharField()
    shipping_city = serializers.CharField(max_length=100)
    shipping_state = serializers.CharField(max_length=100)
    shipping_postal_code = serializers.CharField(max_length=20)
    notes = serializers.CharField(required=False, allow_blank=True)
    trade_in_reference = serializers.CharField(required=False, allow_blank=True)
    trade_in_discount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, default=0)
    pickup_partner_reference = serializers.CharField(required=False, allow_blank=True)
    pickup_location = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["payment_method"] == Order.PaymentMethod.PAY_AT_STORE and not attrs.get("pickup_partner_reference"):
            raise serializers.ValidationError({"pickup_partner_reference": "Required for pay-at-store pickup."})
        return attrs


class ReturnRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnRequest
        fields = ["id", "order", "reason", "status", "admin_note", "requested_at", "updated_at"]
        read_only_fields = ["id", "status", "admin_note", "requested_at", "updated_at"]


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ["id", "order", "return_request", "amount", "status", "provider_reference", "reason", "created_at"]
        read_only_fields = fields


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["from_status", "to_status", "note", "created_at"]
        read_only_fields = fields
