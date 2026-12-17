"""
Module 2 (offers) business rules - the ONLY place coupon / flash-sale / referral logic lives.

Called by our own views AND by teammates (Bhavesh's checkout). Teammates import functions from
here, never our models. Every rule failure raises an M2Error subclass, which DRF turns into
HTTP 400 {"detail": "...", "code": "..."} automatically.

Functions for Bhavesh's checkout (call them INSIDE his transaction.atomic() block, so a later
failure in checkout rolls our changes back too):
    redeem_coupon(user, code, order_total, order_ref)      -> Decimal discount
    release_coupon(order_ref)                              -> int  (order cancelled)
    record_flash_sale_purchase(flash_sale_id, quantity=1)  -> FlashSale
    release_flash_sale_purchase(flash_sale_id, quantity=1) -> None (order cancelled)
"""

import secrets
from dataclasses import dataclass
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .errors import CouponError, FlashSaleError, ReferralError
from .models import CashbackRule, Coupon, CouponRedemption, FlashSale, Referral, ReferralCode

CENT = Decimal("0.01")

REFERRAL_REWARD = Decimal("100.00")  # Rs credited to the referrer when the friend's first order completes
REFERRAL_WINDOW_DAYS = 7  # a code can only be entered within 7 days of signing up
REFERRAL_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I - easy to read aloud
REFERRAL_CODE_LENGTH = 8


def to_money(value) -> Decimal:
    """Any number -> Decimal with exactly 2 decimals (Rs 12.345 -> 12.35)."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Coupons
# ---------------------------------------------------------------------------


@dataclass
class CouponQuote:
    coupon: Coupon
    discount: Decimal
    final_total: Decimal


def compute_discount(coupon: Coupon, order_total: Decimal) -> Decimal:
    if coupon.discount_type == Coupon.DiscountType.PERCENT:
        discount = order_total * coupon.value / 100
        if coupon.max_discount is not None:
            discount = min(discount, coupon.max_discount)
    else:
        discount = coupon.value
    return to_money(min(discount, order_total))  # a discount can never exceed the order


def _check_coupon_rules(coupon: Coupon, user, order_total: Decimal) -> None:
    now = timezone.now()
    if not coupon.is_active:
        raise CouponError("coupon_inactive", "This coupon is not active.")
    if coupon.starts_at > now:
        raise CouponError("coupon_not_started", "This coupon is not valid yet.")
    if coupon.ends_at and coupon.ends_at <= now:
        raise CouponError("coupon_expired", "This coupon has expired.")
    if order_total < coupon.min_order_value:
        short = to_money(coupon.min_order_value - order_total)
        raise CouponError(
            "min_order_not_met",
            f"Add Rs {short} more to use this coupon (minimum order Rs {coupon.min_order_value}).",
        )
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise CouponError("coupon_exhausted", "This coupon has reached its usage limit.")
    used_by_user = CouponRedemption.objects.filter(coupon=coupon, user=user).count()
    if used_by_user >= coupon.per_user_limit:
        raise CouponError("coupon_already_used", "You have already used this coupon.")


def _find_coupon(code: str, lock: bool = False) -> Coupon:
    qs = Coupon.objects.select_for_update() if lock else Coupon.objects.all()
    coupon = qs.filter(code=(code or "").strip().upper()).first()
    if coupon is None:
        raise CouponError("coupon_not_found", "Invalid coupon code.", status_code=404)
    return coupon


def validate_coupon(user, code: str, order_total) -> CouponQuote:
    """Preview only (checkout page 'Apply' button): checks every rule, uses nothing up."""
    order_total = to_money(order_total)
    coupon = _find_coupon(code)
    _check_coupon_rules(coupon, user, order_total)
    discount = compute_discount(coupon, order_total)
    return CouponQuote(coupon=coupon, discount=discount, final_total=order_total - discount)


@transaction.atomic
def redeem_coupon(user, code: str, order_total, order_ref: str) -> Decimal:
    """
    Use the coupon for an order (called by checkout). Locks the coupon row (select_for_update)
    so two buyers can't both take the last use, re-checks every rule, then counts the use.
    Returns the discount in rupees.
    """
    order_total = to_money(order_total)
    coupon = _find_coupon(code, lock=True)
    if CouponRedemption.objects.filter(coupon=coupon, order_ref=order_ref).exists():
        raise CouponError("coupon_already_applied", "This coupon is already applied to this order.")
    _check_coupon_rules(coupon, user, order_total)
    discount = compute_discount(coupon, order_total)
    CouponRedemption.objects.create(coupon=coupon, user=user, order_ref=order_ref, discount_amount=discount)
    Coupon.objects.filter(pk=coupon.pk).update(used_count=F("used_count") + 1)
    return discount


@transaction.atomic
def release_coupon(order_ref: str) -> int:
    """Order cancelled: give the coupon use back. Returns how many redemptions were undone."""
    redemptions = list(CouponRedemption.objects.select_for_update().filter(order_ref=order_ref))
    for r in redemptions:
        Coupon.objects.filter(pk=r.coupon_id).update(used_count=F("used_count") - 1)
        r.delete()
    return len(redemptions)


def public_coupons():
    """Live coupons marked is_public - shown on /price and in the wallet summary."""
    return Coupon.objects.live().filter(is_public=True)


# ---------------------------------------------------------------------------
# Flash sales
# ---------------------------------------------------------------------------


def record_flash_sale_purchase(flash_sale_id, quantity: int = 1) -> FlashSale:
    """
    Count a flash-sale purchase. ONE database UPDATE that only matches if the sale is live AND
    enough stock remains, so two simultaneous buyers can never oversell (the DB check constraint
    offers_flashsale_not_oversold is a second safety net).
    """
    if quantity < 1:
        raise FlashSaleError("invalid_quantity", "Quantity must be at least 1.")
    updated = (
        FlashSale.objects.live()
        .filter(pk=flash_sale_id, sold_count__lte=F("stock_limit") - quantity)
        .update(sold_count=F("sold_count") + quantity)
    )
    if updated:
        return FlashSale.objects.get(pk=flash_sale_id)

    sale = FlashSale.objects.filter(pk=flash_sale_id).first()
    if sale is None:
        raise FlashSaleError("flash_sale_not_found", "Flash sale not found.", status_code=404)
    if not FlashSale.objects.live().filter(pk=flash_sale_id).exists():
        raise FlashSaleError("flash_sale_ended", "This flash sale is not running.")
    raise FlashSaleError("flash_sale_sold_out", f"Only {sale.remaining_stock} left in this flash sale.")


def release_flash_sale_purchase(flash_sale_id, quantity: int = 1) -> None:
    """Order cancelled: put the units back (never below zero)."""
    FlashSale.objects.filter(pk=flash_sale_id, sold_count__gte=quantity).update(
        sold_count=F("sold_count") - quantity
    )


# ---------------------------------------------------------------------------
# Cashback
# ---------------------------------------------------------------------------


def best_cashback(order_total):
    """Pick the live rule that gives the buyer the MOST cashback. Returns (rule, amount) or (None, 0)."""
    order_total = to_money(order_total)
    best_rule, best_amount = None, Decimal("0.00")
    for rule in CashbackRule.objects.live().filter(min_order_value__lte=order_total):
        amount = order_total * rule.percent / 100
        if rule.max_cashback is not None:
            amount = min(amount, rule.max_cashback)
        amount = to_money(amount)
        if amount > best_amount:
            best_rule, best_amount = rule, amount
    return best_rule, best_amount


# ---------------------------------------------------------------------------
# Referrals
# ---------------------------------------------------------------------------


def get_or_create_referral_code(user) -> ReferralCode:
    existing = ReferralCode.objects.filter(user=user).first()
    if existing:
        return existing
    for _ in range(10):  # 32^8 possible codes: a clash is astronomically rare, but retry anyway
        code = "".join(secrets.choice(REFERRAL_ALPHABET) for _ in range(REFERRAL_CODE_LENGTH))
        try:
            with transaction.atomic():
                return ReferralCode.objects.create(user=user, code=code)
        except IntegrityError:
            existing = ReferralCode.objects.filter(user=user).first()
            if existing:  # another request created it at the same moment
                return existing
    raise ReferralError("referral_code_failed", "Could not create a referral code, please retry.", 503)


@transaction.atomic
def apply_referral_code(user, code: str) -> Referral:
    """A newly signed-up user enters a friend's code."""
    ref_code = ReferralCode.objects.select_related("user").filter(code=(code or "").strip().upper()).first()
    if ref_code is None:
        raise ReferralError("referral_code_invalid", "Invalid referral code.", status_code=404)
    if ref_code.user_id == user.pk:
        raise ReferralError("referral_self", "You can't use your own referral code.")
    if Referral.objects.filter(referred=user).exists():
        raise ReferralError("referral_already_applied", "You have already used a referral code.")
    if user.date_joined < timezone.now() - timedelta(days=REFERRAL_WINDOW_DAYS):
        raise ReferralError(
            "referral_window_closed",
            f"Referral codes can only be used within {REFERRAL_WINDOW_DAYS} days of signing up.",
        )
    try:
        with transaction.atomic():
            return Referral.objects.create(referrer=ref_code.user, referred=user, reward_amount=REFERRAL_REWARD)
    except IntegrityError:  # two requests at the same moment: the OneToOne rule stopped the second
        raise ReferralError("referral_already_applied", "You have already used a referral code.")


def referral_stats(user) -> dict:
    code = get_or_create_referral_code(user)
    made = Referral.objects.filter(referrer=user)
    rewarded = made.filter(status=Referral.Status.REWARDED)
    total_earned = sum((r.reward_amount for r in rewarded), Decimal("0.00"))
    return {
        "code": code.code,
        "total_referred": made.count(),
        "rewarded": rewarded.count(),
        "pending": made.filter(status=Referral.Status.PENDING).count(),
        "total_earned": total_earned,
        "reward_per_referral": REFERRAL_REWARD,
    }
