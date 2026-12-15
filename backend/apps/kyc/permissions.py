from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


class IsKYCApproved(BasePermission):
    """
    THE shared gatekeeper for teammates. Use on any view that needs a verified user:

        from rest_framework.permissions import IsAuthenticated
        from apps.kyc.permissions import IsKYCApproved

        permission_classes = [IsAuthenticated, IsKYCApproved]

    If the user is logged in but not KYC-approved, the API answers 403 with
    {"detail": "...", "code": "kyc_required", "kyc_status": "..."}.
    The frontend (lib/api.ts) watches for code == "kyc_required" and opens the KYC modal.
    """

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False  # IsAuthenticated (listed first) already produces the 401
        if user.is_kyc_approved:
            return True
        raise PermissionDenied(
            {
                "detail": "KYC verification is required for this action.",
                "code": "kyc_required",
                "kyc_status": user.kyc_status,
            }
        )
