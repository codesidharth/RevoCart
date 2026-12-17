from rest_framework import serializers

from apps.offers.serializers import (
    CashbackRuleSerializer,
    PublicCouponSerializer,
    ReferralStatsSerializer,
    money_field,
)

from .models import Dispute, EscrowHold, WalletTransaction


class WalletTransactionSerializer(serializers.ModelSerializer):
    """Sidharth's contract keys (id, kind, amount, status, created_at) + order_ref and note."""

    amount = money_field()

    class Meta:
        model = WalletTransaction
        fields = ["id", "kind", "amount", "status", "created_at", "order_ref", "note"]


class WalletSummarySerializer(serializers.Serializer):
    """
    GET /api/wallet/summary/
    First three keys = Sidharth's WalletSummary type (frontend/lib/types/index.ts).
    The rest are extra keys the playbook asks for; extra keys don't break his type.
    """

    cleared_balance = money_field()
    pending_escrow = money_field()
    transactions = WalletTransactionSerializer(many=True)
    pending_cashback = money_field()
    cashback_rules = CashbackRuleSerializer(many=True)
    promo_codes = PublicCouponSerializer(many=True)
    referral = ReferralStatsSerializer()


class DisputeSerializer(serializers.ModelSerializer):
    """A dispute as the buyer sees it."""

    order_ref = serializers.CharField(source="escrow.order_ref")
    amount = money_field(source="escrow.amount")

    class Meta:
        model = Dispute
        fields = [
            "id", "order_ref", "amount", "reason", "description", "status", "resolution",
            "admin_note", "created_at", "resolved_at",
        ]


class AdminDisputeSerializer(DisputeSerializer):
    escrow_id = serializers.UUIDField(source="escrow.id")
    raised_by_email = serializers.EmailField(source="raised_by.email")

    class Meta(DisputeSerializer.Meta):
        fields = DisputeSerializer.Meta.fields + ["escrow_id", "raised_by_email"]


class DisputeCreateInputSerializer(serializers.Serializer):
    """Body of POST /api/wallet/disputes/"""

    order_ref = serializers.CharField(max_length=64)
    reason = serializers.ChoiceField(choices=Dispute.Reason.choices)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")


class AdminEscrowSerializer(serializers.ModelSerializer):
    amount = money_field()
    buyer_email = serializers.SerializerMethodField()
    seller_email = serializers.SerializerMethodField()  # null = RevoCart is the seller
    released_by_email = serializers.SerializerMethodField()
    has_open_dispute = serializers.SerializerMethodField()

    class Meta:
        model = EscrowHold
        fields = [
            "id", "order_ref", "amount", "status", "buyer_email", "seller_email", "has_open_dispute",
            "released_by_email", "released_at", "note", "created_at",
        ]

    def get_buyer_email(self, obj):
        return obj.buyer.email

    def get_seller_email(self, obj):
        return obj.seller.email if obj.seller_id else None

    def get_released_by_email(self, obj):
        return obj.released_by.email if obj.released_by_id else None

    def get_has_open_dispute(self, obj):
        return any(d.status == Dispute.Status.OPEN for d in obj.disputes.all())  # uses prefetch


class EscrowReleaseInputSerializer(serializers.Serializer):
    """Body of POST /api/admin/escrow/release/"""

    escrow_id = serializers.UUIDField()
    action = serializers.ChoiceField(choices=["release", "refund"])
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
