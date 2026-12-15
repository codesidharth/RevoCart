from rest_framework.permissions import BasePermission


class IsStaffSuperuser(BasePermission):
    """Spec: /admin endpoints are guarded by is_staff AND is_superuser."""

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_staff and u.is_superuser)
