from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from django_redis import get_redis_connection
from ..models import StockReservation
from .inventory_service import reserve_stock as db_reserve, release_reservation as db_release

KEY_PREFIX = "revocart:stock-reservation:"


def _redis():
    try:
        return get_redis_connection("default")
    except Exception as exc:
        raise ImproperlyConfigured("A shared Redis cache must be configured with REDIS_URL for stock reservations.") from exc


def create_reservation(*, buyer, product_id, quantity):
    # PostgreSQL row locking and active reservation rows are authoritative.
    reservation = db_reserve(buyer=buyer, product_id=product_id, quantity=quantity)
    try:
        _redis().setex(f"{KEY_PREFIX}{reservation.id}", max(1, int((reservation.expires_at - timezone.now()).total_seconds())), str(reservation.id))
    except Exception:
        db_release(reservation)
        raise
    return reservation


def release(reservation):
    try:
        _redis().delete(f"{KEY_PREFIX}{reservation.id}")
    finally:
        return db_release(reservation)


def refresh_expired_reservations():
    now = timezone.now()
    expired = StockReservation.objects.filter(status=StockReservation.Status.ACTIVE, expires_at__lte=now)
    ids = list(expired.values_list("id", flat=True))
    expired.update(status=StockReservation.Status.EXPIRED)
    if ids:
        try:
            _redis().delete(*[f"{KEY_PREFIX}{item_id}" for item_id in ids])
        except Exception:
            pass
    return len(ids)
