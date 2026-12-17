from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from apps.products.models import Category, Brand, Product
from .models import Cart, CartItem, StockReservation, Order
from .services.inventory_service import reserve_stock, consume_reservation

User = get_user_model()


class InventoryReservationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="buyer@example.com", phone="9000000001",
                                             password="test-password", full_name="Test Buyer", is_active=True)
        category = Category.objects.create(name="Test category")
        brand = Brand.objects.create(name="Test brand")
        self.product = Product.objects.create(sku="TEST-001", name="Test phone", category=category,
                                              brand=brand, condition=Product.Condition.NEW,
                                              price="100.00", stock_quantity=2,
                                              status=Product.Status.ACTIVE)

    def test_reservation_respects_stock(self):
        reserve_stock(buyer=self.user, product_id=self.product.id, quantity=2)
        with self.assertRaises(ValidationError):
            reserve_stock(buyer=self.user, product_id=self.product.id, quantity=1)

    def test_consume_reservation_decrements_stock(self):
        reservation = reserve_stock(buyer=self.user, product_id=self.product.id, quantity=1)
        consume_reservation(reservation)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 1)

    def test_expired_reservation_rejected(self):
        reservation = reserve_stock(buyer=self.user, product_id=self.product.id, quantity=1)
        reservation.expires_at = timezone.now() - timedelta(seconds=1)
        reservation.save(update_fields=["expires_at"])
        with self.assertRaises(ValidationError):
            consume_reservation(reservation)
