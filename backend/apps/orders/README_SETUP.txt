REVOCART ORDERS MODULE - INSTALLATION

1. Back up your existing backend/apps/orders folder.
2. Extract this package and copy its contents into backend/apps/orders/.
   Preserve apps.py if your current version is identical.
3. Ensure django-redis and redis are installed in the backend environment.
   This implementation uses django_redis.get_redis_connection.
4. Ensure REDIS_URL points to the shared Redis service in the backend runtime.
   Local-memory cache is not supported for reservations.
5. From backend/ run:
       python manage.py check
       python manage.py makemigrations orders
       python manage.py migrate
6. Ask the owner of config/urls.py to add:
       path("api/", include("apps.orders.urls")),
   Do not overwrite the shared URL file without coordination.
7. Start backend and test:
       GET    /api/cart/
       POST   /api/cart/items/
       PATCH  /api/cart/items/<cart-item-uuid>/
       DELETE /api/cart/items/<cart-item-uuid>/
       POST   /api/reservations/
       GET    /api/reservations/
       POST   /api/reservations/<reservation-uuid>/release/
       POST   /api/orders/checkout/
       GET    /api/orders/
       GET    /api/orders/<order-uuid>/
       POST   /api/orders/<order-uuid>/cancel/
       POST   /api/returns/
       POST   /api/returns/<return-uuid>/approve/
       POST   /api/returns/<return-uuid>/reject/
       POST   /api/refunds/create_for_return/
       POST   /api/refunds/<refund-uuid>/complete/

IMPORTANT LIMITATIONS / INTEGRATION NOTES
- Checkout creates and consumes stock reservations in the database transaction.
  It is designed for PostgreSQL row-level locking.
- Redis keys expire after 600 seconds; the database reservation expiry timestamp
  is authoritative. Expired rows are cleaned when reservation listing/stock
  allocation occurs. For scheduled cleanup, add a periodic Celery task later.
- Sandbox payment is simulated locally. UPI and wallet stay pending until a real
  provider callback is implemented. Never treat a client-submitted success flag
  as real payment verification.
- Trade-in and partner pickup references are stored as integration references;
  this package does not approve trade-in valuations or query Module 5 stock.
- Refund completion records a status only; real money movement requires a
  payment-provider refund API.
- Return item-level quantities, shipping labels, tax calculations, coupons,
  delivery integrations, wallet ledger accounting, and idempotency keys are
  not provided in this initial module.
- Review business rules and tests with the team before production deployment.
