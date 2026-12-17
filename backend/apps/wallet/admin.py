from django.contrib import admin

from apps.offers.admin import ReadOnlyAdminMixin

from .models import Dispute, EscrowHold, Wallet, WalletTransaction

# Every wallet table is READ-ONLY in Django admin: money moves only through apps.wallet.services
# (locked rows, atomic transactions, audit log). Staff settle escrow via POST /api/admin/escrow/release/.


class WalletTransactionInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = WalletTransaction
    fields = ("kind", "amount", "status", "order_ref", "note", "created_at")
    readonly_fields = fields
    extra = 0
    show_change_link = True


@admin.register(Wallet)
class WalletAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("user", "balance", "updated_at")
    search_fields = ("user__email",)
    inlines = [WalletTransactionInline]


@admin.register(WalletTransaction)
class WalletTransactionAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("wallet", "kind", "amount", "status", "order_ref", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("wallet__user__email", "order_ref")


class DisputeInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = Dispute
    fields = ("raised_by", "reason", "status", "resolution", "created_at")
    readonly_fields = fields
    extra = 0


@admin.register(EscrowHold)
class EscrowHoldAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("order_ref", "amount", "status", "buyer", "seller", "released_by", "released_at", "created_at")
    list_filter = ("status",)
    search_fields = ("order_ref", "buyer__email", "seller__email")
    inlines = [DisputeInline]


@admin.register(Dispute)
class DisputeAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("escrow", "raised_by", "reason", "status", "resolution", "created_at", "resolved_at")
    list_filter = ("status", "reason")
    search_fields = ("escrow__order_ref", "raised_by__email")
