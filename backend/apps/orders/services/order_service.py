from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from ..models import Cart, Order, OrderItem, OrderStatusHistory, StockReservation
from .inventory_service import reserve_stock, consume_reservation
from .payment_service import initiate_payment


@transaction.atomic
def checkout(*, buyer, data):
    cart = Cart.objects.select_for_update().filter(buyer=buyer).first()
    if not cart:
        raise ValidationError("Your cart is empty.")
    items = list(cart.items.select_related("product").all())
    if not items:
        raise ValidationError("Your cart is empty.")

    reservations = []
    subtotal = Decimal("0.00")
    for item in items:
        reservation = reserve_stock(buyer=buyer, product_id=item.product_id, quantity=item.quantity)
        reservations.append(reservation)
        subtotal += item.product.price * item.quantity

    trade_discount = data.get("trade_in_discount", Decimal("0.00"))
    if trade_discount > subtotal:
        raise ValidationError("Trade-in discount cannot exceed the cart subtotal.")
    total = subtotal - trade_discount

    order = Order.objects.create(
        buyer=buyer, payment_method=data["payment_method"], subtotal=subtotal,
        trade_in_discount=trade_discount, trade_in_reference=data.get("trade_in_reference", ""),
        pickup_partner_reference=data.get("pickup_partner_reference", ""),
        pickup_location=data.get("pickup_location", ""),
        shipping_name=data["shipping_name"], shipping_phone=data["shipping_phone"],
        shipping_address=data["shipping_address"], shipping_city=data["shipping_city"],
        shipping_state=data["shipping_state"], shipping_postal_code=data["shipping_postal_code"],
        notes=data.get("notes", ""), total_amount=total,
        status=Order.Status.STOCK_RESERVED,
    )
    for item, reservation in zip(items, reservations):
        OrderItem.objects.create(order=order, product=item.product, product_name=item.product.name,
                                 sku=item.product.sku, unit_price=item.product.price,
                                 quantity=item.quantity, line_total=item.product.price * item.quantity)
        reservation.order_id = order.id if hasattr(reservation, "order_id") else None
        consume_reservation(reservation)

    payment = initiate_payment(order, order.payment_method)
    if order.payment_method == Order.PaymentMethod.COD:
        order.status = Order.Status.COD_CONFIRMED
    elif payment.status == payment.Status.SUCCESS:
        order.status = Order.Status.PAID
    else:
        order.status = Order.Status.PAYMENT_PENDING
    order.save(update_fields=["status", "updated_at"])
    OrderStatusHistory.objects.create(order=order, from_status=Order.Status.PLACED,
                                      to_status=order.status, changed_by=buyer, note="Checkout completed.")
    cart.items.all().delete()
    return order


ALLOWED_TRANSITIONS = {
    Order.Status.PAID: {Order.Status.DISPATCHED, Order.Status.CANCELLED},
    Order.Status.COD_CONFIRMED: {Order.Status.DISPATCHED, Order.Status.CANCELLED},
    Order.Status.PAYMENT_PENDING: {Order.Status.PAID, Order.Status.CANCELLED},
    Order.Status.DISPATCHED: {Order.Status.DELIVERED},
    Order.Status.DELIVERED: {Order.Status.COMPLETED, Order.Status.RETURN_REQUESTED},
    Order.Status.RETURN_REQUESTED: {Order.Status.RETURN_APPROVED},
    Order.Status.RETURN_APPROVED: {Order.Status.REFUNDED},
}


@transaction.atomic
def transition_order(*, order, new_status, actor, note=""):
    order = Order.objects.select_for_update().get(pk=order.pk)
    allowed = ALLOWED_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise ValidationError(f"Transition from {order.status} to {new_status} is not allowed.")
    previous = order.status
    order.status = new_status
    if new_status == Order.Status.CANCELLED:
        order.cancelled_at = timezone.now()
    order.save(update_fields=["status", "cancelled_at", "updated_at"])
    OrderStatusHistory.objects.create(order=order, from_status=previous, to_status=new_status,
                                      changed_by=actor, note=note)
    return order
