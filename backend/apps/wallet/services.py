"""
Module 2 wallet business rules - the ONLY code that moves money.

Safety used everywhere:
- @transaction.atomic: every step of a money change happens, or none does.
- select_for_update(): locks the wallet / escrow row until the transaction ends, so two clicks
  or two admins can never pay out twice or spend the same rupee twice.
- DB check constraints (models.py) as the last line of defence (e.g. balance >= 0).

Functions for Bhavesh's checkout / order flow (call inside his transaction.atomic() block):
    debit_wallet(user, amount, order_ref)               -> WalletTransaction   (needs KYC)
    hold_escrow(order_ref, buyer, amount, seller=None)  -> EscrowHold
    credit_cashback(user, order_ref, order_total)       -> WalletTransaction | None (PENDING)
    complete_order_rewards(user, order_ref)             -> dict  (order finished: clear cashback,
                                                                  reward referrer on first order)
    cancel_order_rewards(user, order_ref)               -> int   (order cancelled)
    refund_to_wallet(user, amount, order_ref, note="")  -> WalletTransaction
"""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.offers.errors import M2Error
from apps.offers.models import CashbackRule, Referral
from apps.offers.services import best_cashback, public_coupons, referral_stats, to_money

from .models import Dispute, EscrowHold, Wallet, WalletTransaction

Kind = WalletTransaction.Kind
TxStatus = WalletTransaction.Status


class WalletError(M2Error):
    pass


def _positive(amount) -> Decimal:
    amount = to_money(amount)
    if amount <= 0:
        raise WalletError("invalid_amount", "Amount must be greater than zero.")
    return amount


def get_wallet(user) -> Wallet:
    return Wallet.objects.get_or_create(user=user)[0]


def _lock_wallet(user) -> Wallet:
    """Create the wallet if needed, then lock its row for the rest of the transaction."""
    wallet = get_wallet(user)
    return Wallet.objects.select_for_update().get(pk=wallet.pk)


# ---------------------------------------------------------------------------
# Money in / out
# ---------------------------------------------------------------------------


@transaction.atomic
def credit_wallet(user, amount, kind, order_ref="", note="") -> WalletTransaction:
    """Add cleared money (cashback, referral, payout, refund)."""
    amount = _positive(amount)
    if kind == Kind.REDEEM:
        raise ValueError("Use debit_wallet() to take money out.")
    wallet = _lock_wallet(user)
    wallet.balance += amount
    wallet.save(update_fields=["balance", "updated_at"])
    return WalletTransaction.objects.create(
        wallet=wallet, kind=kind, amount=amount, status=TxStatus.CLEARED,
        order_ref=order_ref, note=note, cleared_at=timezone.now(),
    )


@transaction.atomic
def debit_wallet(user, amount, order_ref, note="") -> WalletTransaction:
    """Spend wallet money at checkout. Requires approved KYC (README Rule 2)."""
    amount = _positive(amount)
    if not user.is_kyc_approved:
        raise WalletError("kyc_required", "KYC verification is required to use wallet funds.", status_code=403)
    wallet = _lock_wallet(user)
    if wallet.balance < amount:
        raise WalletError("insufficient_balance", f"Not enough wallet balance (available Rs {wallet.balance}).")
    wallet.balance -= amount
    wallet.save(update_fields=["balance", "updated_at"])
    return WalletTransaction.objects.create(
        wallet=wallet, kind=Kind.REDEEM, amount=amount, status=TxStatus.CLEARED,
        order_ref=order_ref, note=note or "Used at checkout", cleared_at=timezone.now(),
    )


def refund_to_wallet(user, amount, order_ref, note="") -> WalletTransaction:
    """Refunds go to the wallet (the project uses no paid payment gateway)."""
    return credit_wallet(user, amount, Kind.REFUND, order_ref=order_ref, note=note or "Refund")


# ---------------------------------------------------------------------------
# Escrow + disputes
# ---------------------------------------------------------------------------


def hold_escrow(order_ref, buyer, amount, seller=None) -> EscrowHold:
    """Hold an order's payment until an admin releases or refunds it."""
    amount = _positive(amount)
    if seller is not None and seller.pk == buyer.pk:
        raise WalletError("invalid_seller", "Buyer and seller cannot be the same person.")
    try:
        with transaction.atomic():
            return EscrowHold.objects.create(order_ref=order_ref, buyer=buyer, seller=seller, amount=amount)
    except IntegrityError:
        raise WalletError("escrow_exists", "Payment for this order is already held.", status_code=409)


@transaction.atomic
def settle_escrow(escrow_id, action: str, admin_user, note="") -> EscrowHold:
    """
    Admin decision on a HELD escrow:
      "release" -> seller's wallet gets the money (RESALE_PAYOUT); no seller = RevoCart keeps it.
      "refund"  -> buyer's wallet gets the money back (REFUND).
    Any OPEN dispute on it is resolved in the same transaction.
    """
    if action not in ("release", "refund"):
        raise WalletError("invalid_action", 'action must be "release" or "refund".')
    escrow = EscrowHold.objects.select_for_update().filter(pk=escrow_id).first()
    if escrow is None:
        raise WalletError("escrow_not_found", "Escrow not found.", status_code=404)
    if escrow.status != EscrowHold.Status.HELD:
        raise WalletError(
            "escrow_already_settled", f"This escrow is already {escrow.get_status_display().lower()}.", status_code=409
        )

    if action == "release":
        if escrow.seller_id:
            credit_wallet(escrow.seller, escrow.amount, Kind.RESALE_PAYOUT, escrow.order_ref, "Escrow released")
        escrow.status = EscrowHold.Status.RELEASED
        resolution = Dispute.Resolution.RELEASED_TO_SELLER
    else:
        credit_wallet(escrow.buyer, escrow.amount, Kind.REFUND, escrow.order_ref, "Escrow refunded")
        escrow.status = EscrowHold.Status.REFUNDED
        resolution = Dispute.Resolution.REFUNDED_TO_BUYER

    now = timezone.now()
    escrow.released_by = admin_user
    escrow.released_at = now
    escrow.note = note
    escrow.save(update_fields=["status", "released_by", "released_at", "note", "updated_at"])
    Dispute.objects.filter(escrow=escrow, status=Dispute.Status.OPEN).update(
        status=Dispute.Status.RESOLVED, resolution=resolution, admin_note=note,
        resolved_by=admin_user, resolved_at=now, updated_at=now,
    )
    return escrow


@transaction.atomic
def raise_dispute(user, order_ref, reason, description="") -> Dispute:
    """The buyer complains about an order whose payment is still held."""
    escrow = EscrowHold.objects.select_for_update().filter(order_ref=order_ref, buyer=user).first()
    if escrow is None:
        raise WalletError("escrow_not_found", "No held payment found for this order.", status_code=404)
    if escrow.status != EscrowHold.Status.HELD:
        raise WalletError("escrow_already_settled", "This order's payment has already been settled.", status_code=409)
    if escrow.disputes.filter(status=Dispute.Status.OPEN).exists():
        raise WalletError("dispute_already_open", "A dispute is already open for this order.", status_code=409)
    return Dispute.objects.create(escrow=escrow, raised_by=user, reason=reason, description=description)


# ---------------------------------------------------------------------------
# Cashback + referral rewards (order lifecycle hooks for Bhavesh)
# ---------------------------------------------------------------------------


@transaction.atomic
def credit_cashback(user, order_ref, order_total):
    """Order placed: add PENDING cashback (best live rule). Calling twice for one order is safe."""
    rule, amount = best_cashback(order_total)
    if amount <= 0:
        return None
    wallet = _lock_wallet(user)
    existing = (
        wallet.transactions.filter(kind=Kind.CASHBACK, order_ref=order_ref).exclude(status=TxStatus.CANCELLED).first()
    )
    if existing:
        return existing
    return WalletTransaction.objects.create(
        wallet=wallet, kind=Kind.CASHBACK, amount=amount, status=TxStatus.PENDING,
        order_ref=order_ref, note=f"{rule.name} ({rule.percent}%)",
    )


@transaction.atomic
def complete_order_rewards(user, order_ref) -> dict:
    """
    Order finished (delivered + return window over): pending cashback -> cleared balance.
    If this is the buyer's first completed order and someone referred them, reward the referrer.
    """
    wallet = _lock_wallet(user)
    pending = list(
        wallet.transactions.select_for_update().filter(kind=Kind.CASHBACK, order_ref=order_ref, status=TxStatus.PENDING)
    )
    cleared = sum((t.amount for t in pending), Decimal("0.00"))
    if pending:
        wallet.balance += cleared
        wallet.save(update_fields=["balance", "updated_at"])
        WalletTransaction.objects.filter(pk__in=[t.pk for t in pending]).update(
            status=TxStatus.CLEARED, cleared_at=timezone.now(), updated_at=timezone.now()
        )

    referral_reward = Decimal("0.00")
    referral = Referral.objects.select_for_update().filter(referred=user, status=Referral.Status.PENDING).first()
    if referral:
        if referral.reward_amount > 0:
            credit_wallet(referral.referrer, referral.reward_amount, Kind.REFERRAL, order_ref,
                          "Your friend completed their first order")
            referral_reward = referral.reward_amount
        referral.status = Referral.Status.REWARDED
        referral.rewarded_at = timezone.now()
        referral.save(update_fields=["status", "rewarded_at", "updated_at"])

    return {"cashback_cleared": cleared, "referral_reward": referral_reward}


@transaction.atomic
def cancel_order_rewards(user, order_ref) -> int:
    """Order cancelled/returned: its pending cashback is cancelled (never paid)."""
    return WalletTransaction.objects.filter(
        wallet__user=user, kind=Kind.CASHBACK, order_ref=order_ref, status=TxStatus.PENDING
    ).update(status=TxStatus.CANCELLED, updated_at=timezone.now())


# ---------------------------------------------------------------------------
# Read side: GET /api/wallet/summary/
# ---------------------------------------------------------------------------


def wallet_summary(user, recent=20) -> dict:
    """Read-only: does not create a wallet row just because someone opened their profile."""
    wallet = Wallet.objects.filter(user=user).first()
    visible = WalletTransaction.objects.filter(wallet__user=user).exclude(status=TxStatus.CANCELLED)
    pending_cashback = visible.filter(kind=Kind.CASHBACK, status=TxStatus.PENDING).aggregate(s=Sum("amount"))["s"]
    # Money other people paid for things THIS user sold, still held in escrow.
    pending_escrow = EscrowHold.objects.filter(seller=user, status=EscrowHold.Status.HELD).aggregate(s=Sum("amount"))["s"]
    return {
        "cleared_balance": wallet.balance if wallet else Decimal("0.00"),
        "pending_escrow": pending_escrow or Decimal("0.00"),
        "pending_cashback": pending_cashback or Decimal("0.00"),
        "transactions": visible[:recent],
        "cashback_rules": CashbackRule.objects.live(),
        "promo_codes": public_coupons(),
        "referral": referral_stats(user),
    }
