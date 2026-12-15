from .models import AdminAuditLog


def get_client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_admin_action(request, action: str, target_type: str, target_id, diff: dict | None = None):
    """
    Call this from ANY admin endpoint (teammates too):

        from apps.analytics.utils import log_admin_action
        log_admin_action(request, "ESCROW_RELEASE", "Wallet", wallet.id, {"amount": [0, 500]})
    """
    return AdminAuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        diff=diff or {},
        ip_address=get_client_ip(request),
    )
