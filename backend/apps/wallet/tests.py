"""
Module 2 (wallet) tests.  Run:  docker compose exec backend python manage.py test apps.wallet
"""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase

from apps.analytics.models import AdminAuditLog
from apps.offers import services as offer_services
from apps.offers.models import CashbackRule, Coupon, Referral
from apps.offers.testing import LOCMEM_CACHE, M2_TEST_URLPATTERNS, make_admin, make_user

from . import services
from .models import Dispute, EscrowHold, Wallet, WalletTransaction
from .services import WalletError

urlpatterns = M2_TEST_URLPATTERNS

Kind = WalletTransaction.Kind


def balance(user):
    return Wallet.objects.get(user=user).balance


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE)
class WalletMoneyTests(TestCase):
    def setUp(self):
        self.buyer = make_user(kyc_approved=True)

    def test_credit_then_debit(self):
        services.credit_wallet(self.buyer, 500, Kind.REFUND, "o-1")
        tx = services.debit_wallet(self.buyer, "120.50", "o-2")
        self.assertEqual((tx.kind, tx.status, tx.amount), (Kind.REDEEM, "CLEARED", Decimal("120.50")))
        self.assertEqual(balance(self.buyer), Decimal("379.50"))

    def test_debit_needs_kyc_and_enough_balance(self):
        no_kyc = make_user()
        with self.assertRaises(WalletError) as ctx:
            services.debit_wallet(no_kyc, 10, "o-1")
        self.assertEqual((ctx.exception.code, ctx.exception.status_code), ("kyc_required", 403))

        services.credit_wallet(self.buyer, 100, Kind.REFUND, "o-1")
        with self.assertRaises(WalletError) as ctx:
            services.debit_wallet(self.buyer, "100.01", "o-2")
        self.assertEqual(ctx.exception.code, "insufficient_balance")
        self.assertEqual(balance(self.buyer), Decimal("100.00"))  # nothing taken

    def test_invalid_amounts_are_refused(self):
        for bad in (0, -5):
            with self.assertRaises(WalletError) as ctx:
                services.credit_wallet(self.buyer, bad, Kind.REFUND)
            self.assertEqual(ctx.exception.code, "invalid_amount")

    def test_database_refuses_negative_balance(self):
        wallet = services.get_wallet(self.buyer)
        wallet.balance = Decimal("-1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            wallet.save()

    def test_transactions_cannot_be_deleted(self):
        tx = services.credit_wallet(self.buyer, 50, Kind.REFUND)
        with self.assertRaises(PermissionError):
            tx.delete()


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE)
class EscrowServiceTests(TestCase):
    def setUp(self):
        self.buyer = make_user(kyc_approved=True)
        self.seller = make_user()
        self.admin = make_admin()

    def test_release_pays_seller_wallet(self):
        hold = services.hold_escrow("o-1", self.buyer, 15000, seller=self.seller)
        services.settle_escrow(hold.pk, "release", self.admin, "Buyer confirmed")
        hold.refresh_from_db()
        self.assertEqual((hold.status, hold.released_by), (EscrowHold.Status.RELEASED, self.admin))
        self.assertEqual(balance(self.seller), Decimal("15000.00"))
        self.assertEqual(WalletTransaction.objects.get(wallet__user=self.seller).kind, Kind.RESALE_PAYOUT)

    def test_release_without_seller_credits_nobody(self):
        hold = services.hold_escrow("o-1", self.buyer, 999)  # RevoCart's own stock
        services.settle_escrow(hold.pk, "release", self.admin)
        self.assertFalse(WalletTransaction.objects.exists())

    def test_refund_pays_buyer_and_resolves_open_dispute(self):
        hold = services.hold_escrow("o-1", self.buyer, 2000, seller=self.seller)
        dispute = services.raise_dispute(self.buyer, "o-1", Dispute.Reason.DAMAGED, "Cracked screen")
        services.settle_escrow(hold.pk, "refund", self.admin, "Photos confirm damage")
        dispute.refresh_from_db()
        self.assertEqual(balance(self.buyer), Decimal("2000.00"))
        self.assertEqual((dispute.status, dispute.resolution), ("RESOLVED", "REFUNDED_TO_BUYER"))
        self.assertEqual(dispute.admin_note, "Photos confirm damage")

    def test_cannot_settle_twice_or_hold_twice(self):
        hold = services.hold_escrow("o-1", self.buyer, 100, seller=self.seller)
        services.settle_escrow(hold.pk, "release", self.admin)
        with self.assertRaises(WalletError) as ctx:
            services.settle_escrow(hold.pk, "refund", self.admin)
        self.assertEqual((ctx.exception.code, ctx.exception.status_code), ("escrow_already_settled", 409))
        self.assertEqual(balance(self.seller), Decimal("100.00"))  # paid exactly once
        with self.assertRaises(WalletError) as ctx:
            services.hold_escrow("o-1", self.buyer, 100)
        self.assertEqual(ctx.exception.code, "escrow_exists")

    def test_dispute_rules(self):
        services.hold_escrow("o-1", self.buyer, 100, seller=self.seller)
        with self.assertRaises(WalletError) as ctx:
            services.raise_dispute(self.seller, "o-1", Dispute.Reason.OTHER)  # not the buyer
        self.assertEqual(ctx.exception.code, "escrow_not_found")
        services.raise_dispute(self.buyer, "o-1", Dispute.Reason.NOT_RECEIVED)
        with self.assertRaises(WalletError) as ctx:
            services.raise_dispute(self.buyer, "o-1", Dispute.Reason.OTHER)
        self.assertEqual(ctx.exception.code, "dispute_already_open")

    def test_seller_cannot_be_buyer(self):
        with self.assertRaises(WalletError) as ctx:
            services.hold_escrow("o-1", self.buyer, 100, seller=self.buyer)
        self.assertEqual(ctx.exception.code, "invalid_seller")


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE)
class OrderRewardTests(TestCase):
    """The order-lifecycle hooks Bhavesh's checkout will call."""

    def setUp(self):
        CashbackRule.objects.create(name="Festive", percent=Decimal("5"), max_cashback=Decimal("300"))
        self.friend = make_user()
        self.buyer = make_user(kyc_approved=True)
        offer_services.apply_referral_code(self.buyer, offer_services.get_or_create_referral_code(self.friend).code)

    def test_full_order_lifecycle(self):
        tx = services.credit_cashback(self.buyer, "o-1", 4000)  # order placed -> 5% = 200 pending
        self.assertEqual((tx.amount, tx.status), (Decimal("200.00"), "PENDING"))
        self.assertEqual(services.credit_cashback(self.buyer, "o-1", 4000).pk, tx.pk)  # idempotent
        self.assertEqual(balance(self.buyer), Decimal("0.00"))  # pending is not spendable

        result = services.complete_order_rewards(self.buyer, "o-1")  # order finished
        self.assertEqual(result, {"cashback_cleared": Decimal("200.00"), "referral_reward": Decimal("100.00")})
        self.assertEqual(balance(self.buyer), Decimal("200.00"))
        self.assertEqual(balance(self.friend), Decimal("100.00"))
        self.assertEqual(Referral.objects.get().status, Referral.Status.REWARDED)

        services.credit_cashback(self.buyer, "o-2", 4000)
        result = services.complete_order_rewards(self.buyer, "o-2")  # second order: no referral again
        self.assertEqual(result["referral_reward"], Decimal("0.00"))
        self.assertEqual(balance(self.friend), Decimal("100.00"))

    def test_cancelled_order_cancels_pending_cashback(self):
        services.credit_cashback(self.buyer, "o-1", 4000)
        self.assertEqual(services.cancel_order_rewards(self.buyer, "o-1"), 1)
        services.complete_order_rewards(self.buyer, "o-1")
        self.assertEqual(balance(self.buyer), Decimal("0.00"))

    def test_no_cashback_rule_means_no_transaction(self):
        CashbackRule.objects.all().delete()
        self.assertIsNone(services.credit_cashback(self.buyer, "o-1", 4000))


@override_settings(ROOT_URLCONF=__name__, CACHES=LOCMEM_CACHE)
class WalletApiTests(APITestCase):
    def setUp(self):
        self.buyer = make_user(kyc_approved=True)
        self.seller = make_user()
        self.admin = make_admin()

    def test_summary_matches_sidharths_contract(self):
        self.assertEqual(self.client.get("/api/wallet/summary/").status_code, 401)
        Coupon.objects.create(code="PUBLIC5", discount_type="FLAT", value=Decimal("50"), is_public=True)
        services.credit_wallet(self.seller, 500, Kind.REFUND, "o-0")
        services.hold_escrow("o-1", self.buyer, 1200, seller=self.seller)
        self.client.force_authenticate(self.seller)
        data = self.client.get("/api/wallet/summary/").json()
        self.assertEqual(data["cleared_balance"], 500.0)
        self.assertEqual(data["pending_escrow"], 1200.0)
        self.assertEqual(set(data["transactions"][0]) >= {"id", "kind", "amount", "status", "created_at"}, True)
        self.assertEqual(data["transactions"][0]["kind"], "REFUND")
        self.assertEqual([c["code"] for c in data["promo_codes"]], ["PUBLIC5"])
        self.assertEqual(len(data["referral"]["code"]), 8)
        self.assertFalse(Wallet.objects.filter(user=self.buyer).exists())  # GET never creates wallets for others

    def test_new_user_summary_is_zero_and_creates_nothing(self):
        self.client.force_authenticate(self.buyer)
        data = self.client.get("/api/wallet/summary/").json()
        self.assertEqual((data["cleared_balance"], data["pending_escrow"], data["transactions"]), (0.0, 0.0, []))
        self.assertFalse(Wallet.objects.filter(user=self.buyer).exists())

    def test_transactions_are_paginated_and_private(self):
        for i in range(3):
            services.credit_wallet(self.buyer, 10, Kind.REFUND, f"o-{i}")
        services.credit_wallet(self.seller, 10, Kind.REFUND, "other")
        self.client.force_authenticate(self.buyer)
        page = self.client.get("/api/wallet/transactions/?page_size=2").json()
        self.assertEqual((page["count"], len(page["results"])), (3, 2))
        self.assertIsNotNone(page["next"])

    def test_dispute_endpoints(self):
        services.hold_escrow("o-1", self.buyer, 800, seller=self.seller)
        body = {"order_ref": "o-1", "reason": "DAMAGED", "description": "Screen cracked"}
        self.client.force_authenticate(self.seller)  # no KYC -> KYC gate
        r = self.client.post("/api/wallet/disputes/", body, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (403, "kyc_required"))

        self.client.force_authenticate(self.buyer)
        r = self.client.post("/api/wallet/disputes/", body, format="json")
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual((r.json()["status"], r.json()["amount"]), ("OPEN", 800.0))
        r = self.client.post("/api/wallet/disputes/", body, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (409, "dispute_already_open"))
        self.assertEqual(len(self.client.get("/api/wallet/disputes/").json()), 1)

    def test_admin_endpoints_are_admin_only(self):
        self.client.force_authenticate(self.buyer)
        for method, url in [("get", "/api/admin/escrow/"), ("post", "/api/admin/escrow/release/"),
                            ("get", "/api/admin/disputes/")]:
            self.assertEqual(getattr(self.client, method)(url).status_code, 403, url)

    def test_admin_release_moves_money_and_writes_audit_log(self):
        hold = services.hold_escrow("o-1", self.buyer, 15000, seller=self.seller)
        services.raise_dispute(self.buyer, "o-1", "NOT_AS_DESCRIBED")
        self.client.force_authenticate(self.admin)

        listing = self.client.get("/api/admin/escrow/?status=held").json()
        self.assertEqual((listing["count"], listing["results"][0]["has_open_dispute"]), (1, True))
        self.assertEqual(self.client.get("/api/admin/disputes/?status=OPEN").json()["count"], 1)

        body = {"escrow_id": str(hold.pk), "action": "release", "note": "Seller proved condition"}
        r = self.client.post("/api/admin/escrow/release/", body, format="json")
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["status"], "RELEASED")
        self.assertEqual(balance(self.seller), Decimal("15000.00"))
        log = AdminAuditLog.objects.get(action="ESCROW_RELEASE")
        self.assertEqual((log.actor, log.target_id, log.diff["status"]), (self.admin, str(hold.pk), ["HELD", "RELEASED"]))
        self.assertEqual(self.client.get("/api/admin/disputes/?status=OPEN").json()["count"], 0)

        r = self.client.post("/api/admin/escrow/release/", body, format="json")  # double click
        self.assertEqual((r.status_code, r.json()["code"]), (409, "escrow_already_settled"))
        self.assertEqual(AdminAuditLog.objects.filter(action__startswith="ESCROW").count(), 1)

        r = self.client.post("/api/admin/escrow/release/", {"escrow_id": "not-a-uuid", "action": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
