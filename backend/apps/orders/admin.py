from django.contrib import admin
from .models import (Cart, CartItem, StockReservation, Order, OrderItem, Payment,
                     OrderStatusHistory, ReturnRequest, Refund)


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "buyer", "created_at", "updated_at")
    search_fields = ("buyer__email",)
    inlines = [CartItemInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "sku", "unit_price", "quantity", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "buyer", "status", "payment_method", "total_amount", "placed_at")
    list_filter = ("status", "payment_method", "placed_at")
    search_fields = ("order_number", "buyer__email")
    readonly_fields = ("order_number", "placed_at", "updated_at")
    inlines = [OrderItemInline]


for model in [StockReservation, Payment, OrderStatusHistory, ReturnRequest, Refund]:
    admin.site.register(model)
