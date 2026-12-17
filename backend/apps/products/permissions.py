
from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.authentication.models import User


class IsSuperAdmin(BasePermission):
    """
    Only staff superusers can perform Super Admin operations.
    """

    message = "Only Super Admin can perform this operation."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_staff
            and user.is_superuser
        )


class IsCatalogAdmin(BasePermission):
    """
    Public users can read the active catalog.
    Only Super Admin can create, update or delete catalog records.
    """

    message = "Only Super Admin can manage the product catalog."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True

        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.role == User.Role.ADMIN
            and user.is_staff
            and user.is_superuser
        )


class IsBuyerOrSeller(BasePermission):
    """
    Allows registered buyers and sellers.
    """

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.role in [
                User.Role.BUYER,
                User.Role.SELLER,
            ]
        )


class IsKYCApprovedUser(BasePermission):
    """
    Allows only KYC-approved authenticated users.
    """

    message = "KYC approval is required."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_kyc_approved
        )


class IsBuyerOrApprovedSeller(BasePermission):
    """
    Allows buyers and sellers with approved KYC.
    """

    message = "Approved Buyer or Seller KYC is required."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.role in [
                User.Role.BUYER,
                User.Role.SELLER,
            ]
            and user.is_kyc_approved
        )


class IsStorePartner(BasePermission):
    """
    Restricts store operations to store partners.
    Object-level store ownership checks must also be applied.
    """

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.role == User.Role.STORE_PARTNER
        )


class IsBuyer(BasePermission):
    """
    Allows only authenticated Buyer accounts to access wishlist features.
    """

    message = "Only registered buyers can access the wishlist."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.role == User.Role.BUYER
        )
