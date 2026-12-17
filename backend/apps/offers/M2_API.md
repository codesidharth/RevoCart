# Module 2: Home Feed, Offers, Wallet & Escrow (owner: Varun)

Apps: `backend/apps/offers/` and `backend/apps/wallet/`. Branch: `feat/m2-offers-wallet`.

## 1. URL setup (Sidharth: add to `backend/config/urls.py`)

```python
path("api/home/", include("apps.offers.home_urls")),
path("api/offers/", include("apps.offers.urls")),
path("api/wallet/", include("apps.wallet.urls")),
path("api/admin/", include("apps.wallet.admin_urls")),   # escrow/ + disputes/
```

## 2. Conventions

- **Money** is a JSON **number** with 2 decimals (`38999.0`), matching `frontend/lib/types` (`price: number`).
- **Images** are absolute URLs (`http://localhost:8000/media/offers/...`).
- **Errors** use one shape, the same as the KYC gate:
  `{"detail": "Human message", "code": "machine_code"}` with HTTP 400 / 403 / 404 / 409.
- **Lists** for admin and history are paginated as `{count, next, previous, results}` (the `Paginated<T>` type).
  `?page=2&page_size=50` (max 100).

## 3. Endpoints

| Method & path | Auth | Purpose |
|---|---|---|
| `GET /api/home/layout/` | Public | All 9 homepage sections (Redis-cached 60 s) |
| `GET /api/offers/active/` | Public | Public coupons, cashback rules and running flash sales (`/price` page) |
| `POST /api/offers/coupons/validate/` | Login | Coupon preview for the checkout "Apply" box (uses nothing up) |
| `GET /api/offers/referral/` | Login | My referral code and stats |
| `POST /api/offers/referral/apply/` | Login | Enter a friend's code (within 7 days of signing up) |
| `GET /api/wallet/summary/` | Login | Balances, latest 20 transactions, cashback rules, promo codes, referral |
| `GET /api/wallet/transactions/` | Login | Full wallet history (paginated) |
| `GET /api/wallet/disputes/` | Login | My disputes |
| `POST /api/wallet/disputes/` | Login + **KYC** | Raise a dispute on an order whose payment is held |
| `GET /api/admin/escrow/?status=HELD` | Admin | Escrow holds (paginated) |
| `POST /api/admin/escrow/release/` | Admin | Release to seller or refund buyer; writes the audit log |
| `GET /api/admin/disputes/?status=OPEN` | Admin | Disputes (paginated) |

### `GET /api/home/layout/`

```json
{
  "hero_banners": [{"id": "uuid", "title": "Diwali Sale", "subtitle": "Up to 40% off",
                    "image": "http://.../media/offers/herobanner/ab12.png", "link_url": "/buy?sale=diwali"}],
  "flash_sales": [{"id": "uuid", "title": "iPhone 13", "product_ref": "p-123", "image": "http://...",
                   "original_price": 49999.0, "sale_price": 38999.0, "discount_percent": 22,
                   "remaining_stock": 12, "ends_at": "2026-12-17T21:00:00+05:30"}],
  "deals_of_the_day": [{"id": "uuid", "title": "...", "product_ref": "...", "image": "...",
                        "original_price": 1000.0, "deal_price": 750.0, "discount_percent": 25, "ends_at": null}],
  "brand_shortcuts": [{"id": "uuid", "name": "Apple", "image": "...", "link_url": "/buy?brand=apple"}],
  "category_highlights": [{"id": "uuid", "name": "Phones", "tagline": "...", "image": "...", "link_url": "..."}],
  "featured_refurbished": [],
  "store_map_preview": [],
  "customer_reviews": [],
  "trade_in_promo": {"id": "uuid", "title": "...", "description": "...", "bonus_amount": 1000.0,
                     "image": "...", "link_url": "/sell"},
  "generated_at": "2026-12-17T12:00:00+00:00"
}
```

- `featured_refurbished` (Bhavesh), `store_map_preview` (Sumit) and `customer_reviews` (no owner yet) are always
  `[]` until those modules exist. They are never missing, so the screen can already render them.
- `trade_in_promo` is one object or `null`.
- Flash sales: sold-out items are hidden. Clicking a card opens `/buy/<product_ref>`.

### `POST /api/offers/coupons/validate/`

Request `{"code": "diwali10", "order_total": 2000}`. The reply is always 200:

```json
{"valid": true,  "code": "DIWALI10", "discount": 200.0, "final_total": 1800.0, "message": "Coupon applied: you save Rs 200.00."}
{"valid": false, "code": "OLD10", "error_code": "coupon_expired", "message": "This coupon has expired.", "discount": 0, "final_total": 2000.0}
```

`error_code` values: `coupon_not_found`, `coupon_inactive`, `coupon_not_started`, `coupon_expired`,
`min_order_not_met`, `coupon_exhausted`, `coupon_already_used`.

### `GET /api/wallet/summary/`

The first three keys are Sidharth's `WalletSummary` type; the rest are extra.

```json
{
  "cleared_balance": 500.0,
  "pending_escrow": 1200.0,
  "transactions": [{"id": "uuid", "kind": "REFUND", "amount": 500.0, "status": "CLEARED",
                    "created_at": "...", "order_ref": "o-0", "note": "Refund"}],
  "pending_cashback": 200.0,
  "cashback_rules": [{"id": "uuid", "name": "Festive", "percent": 5.0, "max_cashback": 300.0, "min_order_value": 0.0, "ends_at": null}],
  "promo_codes": [{"code": "PUBLIC5", "description": "", "discount_type": "FLAT", "value": 50.0,
                   "max_discount": null, "min_order_value": 0.0, "ends_at": null}],
  "referral": {"code": "PF6YJQ69", "total_referred": 0, "rewarded": 0, "pending": 0,
               "total_earned": 0.0, "reward_per_referral": 100.0}
}
```

- `cleared_balance`: money the user can spend.
- `pending_escrow`: money buyers paid for things THIS user sold, still held.
- `pending_cashback`: cashback waiting for the order to complete.
- `kind`: `CASHBACK`, `REFERRAL`, `RESALE_PAYOUT`, `REFUND` or `REDEEM` (REDEEM = money out).
- `status`: `PENDING` or `CLEARED` (cancelled rows are hidden).

### `POST /api/wallet/disputes/` (needs KYC)

Request `{"order_ref": "o-1", "reason": "DAMAGED", "description": "Screen cracked"}`.
`reason` is `NOT_RECEIVED`, `NOT_AS_DESCRIBED`, `DAMAGED` or `OTHER`. Errors: `escrow_not_found` (404),
`escrow_already_settled` (409), `dispute_already_open` (409), `kyc_required` (403).

### `POST /api/admin/escrow/release/` (admin)

Request `{"escrow_id": "uuid", "action": "release" | "refund", "note": "why"}`.

- `release`: the seller's wallet gets the money (`RESALE_PAYOUT`). With no seller, RevoCart sold the item, so
  nobody is credited.
- `refund`: the buyer's wallet gets the money (`REFUND`).
- Any open dispute is resolved in the same step, and an `ESCROW_RELEASE` / `ESCROW_REFUND` audit-log entry is
  written in the same database transaction.
- A second click answers 409 `escrow_already_settled`; the money moves exactly once.

## 4. For Bhavesh: calling M2 from checkout and orders

Import **functions**, never M2 models. Call them **inside your `transaction.atomic()`**, so if anything later
in checkout fails, our changes roll back with yours. Every failure raises an `M2Error`, which DRF turns into
HTTP 400/403/404/409 `{"detail", "code"}` automatically.

```python
from django.db import transaction
from apps.offers.services import redeem_coupon, record_flash_sale_purchase
from apps.wallet.services import debit_wallet, hold_escrow, credit_cashback

with transaction.atomic():
    order = ...  # your Order row
    discount = redeem_coupon(user, code, order_total, order_ref=str(order.id)) if code else 0
    record_flash_sale_purchase(flash_sale_id, quantity=1)             # only for flash-sale items
    if wallet_amount:
        debit_wallet(user, wallet_amount, order_ref=str(order.id))     # needs KYC
    hold_escrow(str(order.id), buyer=user, amount=amount_paid, seller=seller_or_None)
    credit_cashback(user, str(order.id), order_total)                 # PENDING cashback
```

| When | Call |
|---|---|
| Order finished (delivered and return window over) | `apps.wallet.services.complete_order_rewards(user, order_ref)`: pending cashback becomes balance, and the referrer is rewarded on the buyer's first order |
| Order cancelled | `apps.offers.services.release_coupon(order_ref)`, `release_flash_sale_purchase(flash_sale_id, qty)`, `apps.wallet.services.cancel_order_rewards(user, order_ref)`, and `refund_to_wallet(user, amount, order_ref)` for any wallet money used |

Error codes you may see: `coupon_*`, `flash_sale_sold_out`, `flash_sale_ended`, `insufficient_balance`,
`kyc_required`, `escrow_exists`.

## 5. Not built yet (waiting on teammates)

- `product_ref` and `order_ref` are text ids. They become ForeignKeys (one small M2 migration) once M3's
  `Product` and `Order` models are merged.
- Homepage `featured_refurbished` (M3), `store_map_preview` (M5) and `customer_reviews` (owner to be decided).
- There is no `/admin` tab for homepage content yet; staff use Django admin (`/django-admin/` → Offers).

## 6. Tests

```powershell
docker compose exec backend python manage.py test apps.offers apps.wallet
```

There are 43 tests (homepage, coupons, flash sales, cashback, referrals, wallet, escrow, disputes and
admin permissions). Tests use their own URL list and an in-memory cache, so they need neither
`config/urls.py` nor Redis. A Postman collection is in `backend/apps/offers/M2.postman_collection.json`.
