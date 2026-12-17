"""
Module 2 wallet: balances, the transaction history, escrow holds and disputes.

Money only ever moves through apps.wallet.services (locked rows + atomic transactions).
Django admin shows these tables read-only, so nobody can type a balance in by hand.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.offers.models import MONEY, TimeStampedModel


class Wallet(TimeStampedModel):
    """One per user. balance = cleared money the user can spend (pending cashback is NOT included)."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="wallet")
    balance = models.DecimalField(**MONEY, default=0)

    class Meta:
        constraints = [
            # Last line of defence: Postgres itself refuses a negative balance.
            models.CheckConstraint(condition=Q(balance__gte=0), name="wallet_balance_not_negative"),
        ]

    def __str__(self):
        return f"{self.user} - Rs {self.balance}"


class WalletTransaction(TimeStampedModel):
    """
    The history of every rupee in or out. Amount is always positive; the KIND says the direction
    (REDEEM = money out, everything else = money in). Rows are never deleted.
    """

    # Exactly the kinds in Sidharth's frontend type WalletSummary (frontend/lib/types/index.ts).
    class Kind(models.TextChoices):
        CASHBACK = "CASHBACK", "Cashback"
        REFERRAL = "REFERRAL", "Referral reward"
        RESALE_PAYOUT = "RESALE_PAYOUT", "Resale payout (escrow released)"
        REFUND = "REFUND", "Refund"
        REDEEM = "REDEEM", "Spent at checkout"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"  # e.g. cashback waiting for the order to complete
        CLEARED = "CLEARED", "Cleared"  # counted in the balance
        CANCELLED = "CANCELLED", "Cancelled"  # order cancelled; never counted, hidden from the user

    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="transactions")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    amount = models.DecimalField(**MONEY)
    status = models.CharField(max_length=10, choices=Status.choices)
    order_ref = models.CharField(max_length=64, blank=True, help_text="M3 Order id (becomes a FK later)")
    note = models.CharField(max_length=200, blank=True)
    cleared_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="wallet_tx_amount_positive"),
        ]
        indexes = [
            models.Index(fields=["wallet", "-created_at"], name="wallet_tx_wallet_recent"),
            models.Index(fields=["order_ref"], name="wallet_tx_order_ref"),
        ]

    def __str__(self):
        return f"{self.kind} Rs {self.amount} ({self.status})"

    def delete(self, *args, **kwargs):
        raise PermissionError("Wallet transactions are permanent history and cannot be deleted.")


class EscrowHold(TimeStampedModel):
    """
    Money paid for an order, held until an admin releases it to the seller or refunds the buyer.
    seller is empty when RevoCart itself sells the item (refurbished stock): releasing then just
    closes the hold, because the money already belongs to RevoCart.
    """

    class Status(models.TextChoices):
        HELD = "HELD", "Held"
        RELEASED = "RELEASED", "Released to seller"
        REFUNDED = "REFUNDED", "Refunded to buyer"

    order_ref = models.CharField(max_length=64, unique=True, help_text="M3 Order id (becomes a FK later)")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="escrow_payments")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="escrow_incoming"
    )
    amount = models.DecimalField(**MONEY)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.HELD)
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    released_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="wallet_escrow_amount_positive"),
            models.CheckConstraint(
                condition=Q(seller__isnull=True) | ~Q(seller=models.F("buyer")), name="wallet_escrow_seller_not_buyer"
            ),
        ]

    def __str__(self):
        return f"Escrow {self.order_ref} Rs {self.amount} ({self.status})"


class Dispute(TimeStampedModel):
    """A buyer's complaint about an order. An admin settles it via the escrow release endpoint."""

    class Reason(models.TextChoices):
        NOT_RECEIVED = "NOT_RECEIVED", "Item not received"
        NOT_AS_DESCRIBED = "NOT_AS_DESCRIBED", "Not as described"
        DAMAGED = "DAMAGED", "Damaged / defective"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        RESOLVED = "RESOLVED", "Resolved"

    class Resolution(models.TextChoices):
        RELEASED_TO_SELLER = "RELEASED_TO_SELLER", "Released to seller"
        REFUNDED_TO_BUYER = "REFUNDED_TO_BUYER", "Refunded to buyer"

    escrow = models.ForeignKey(EscrowHold, on_delete=models.PROTECT, related_name="disputes")
    raised_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="disputes_raised")
    reason = models.CharField(max_length=20, choices=Reason.choices)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    resolution = models.CharField(max_length=20, choices=Resolution.choices, blank=True)
    admin_note = models.CharField(max_length=500, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Only ONE open dispute per escrow (a partial unique index: applies to OPEN rows only).
            models.UniqueConstraint(
                fields=["escrow"], condition=Q(status="OPEN"), name="wallet_one_open_dispute_per_escrow"
            ),
        ]

    def __str__(self):
        return f"Dispute on {self.escrow.order_ref} ({self.status})"
