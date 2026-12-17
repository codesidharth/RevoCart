from datetime import timedelta
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.core.exceptions import ValidationError
from apps.products.models import Product
from ..models import StockReservation

RESERVATION_SECONDS = 600


def expire_product_reservations(product):
    now = timezone.now()
    StockReservation.objects.filter(product=product, status=StockReservation.Status.ACTIVE,
                                    expires_at__lte=now).update(status=StockReservation.Status.EXPIRED)


@transaction.atomic
def reserve_stock(*, buyer, product_id, quantity):
    if quantity < 1:
        raise ValidationError("Quantity must be at least 1.")
    product = Product.objects.select_for_update().filter(pk=product_id).first()
    if not product or product.status != Product.Status.ACTIVE:
        raise ValidationError("Product is not available.")
    expire_product_reservations(product)
    reserved = StockReservation.objects.filter(product=product, status=StockReservation.Status.ACTIVE,
                                                 expires_at__gt=timezone.now()).aggregate(total=Sum("quantity"))["total"] or 0
    available = product.stock_quantity - reserved
    if available < quantity:
        raise ValidationError(f"Insufficient stock. Available quantity: {max(available, 0)}.")
    return StockReservation.objects.create(
        buyer=buyer, product=product, quantity=quantity,
        expires_at=timezone.now() + timedelta(seconds=RESERVATION_SECONDS)
    )


@transaction.atomic
def release_reservation(reservation, *, expired=False):
    reservation = StockReservation.objects.select_for_update().get(pk=reservation.pk)
    if reservation.status == StockReservation.Status.ACTIVE:
        reservation.status = StockReservation.Status.EXPIRED if expired else StockReservation.Status.RELEASED
        reservation.save(update_fields=["status", "updated_at"])
    return reservation


@transaction.atomic
def consume_reservation(reservation):
    reservation = StockReservation.objects.select_for_update().select_related("product").get(pk=reservation.pk)
    if reservation.status != StockReservation.Status.ACTIVE or reservation.expires_at <= timezone.now():
        if reservation.status == StockReservation.Status.ACTIVE:
            reservation.status = StockReservation.Status.EXPIRED
            reservation.save(update_fields=["status", "updated_at"])
        raise ValidationError("Stock reservation has expired or is no longer active.")
    product = Product.objects.select_for_update().get(pk=reservation.product_id)
    if product.stock_quantity < reservation.quantity:
        raise ValidationError("Stock is no longer sufficient.")
    product.stock_quantity -= reservation.quantity
    if product.stock_quantity == 0:
        product.status = Product.Status.OUT_OF_STOCK
    product.save(update_fields=["stock_quantity", "status", "updated_at"])
    reservation.status = StockReservation.Status.CONSUMED
    reservation.save(update_fields=["status", "updated_at"])
    return product
