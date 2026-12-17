from rest_framework.permissions import BasePermission, SAFE_METHODS


def has_role(user, *roles):
    return bool(user and user.is_authenticated and (user.role in roles or user.is_superuser))


class IsBuyer(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "BUYER")


class IsOrderAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.is_superuser or (request.user.role == "ADMIN" and request.user.is_staff)))


class IsBuyerOrOrderAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.role == "BUYER" or request.user.is_superuser or
                     (request.user.role == "ADMIN" and request.user.is_staff)))
from rest_framework.permissions import BasePermission, SAFE_METHODS


def has_role(user, *roles):
    return bool(user and user.is_authenticated and (user.role in roles or user.is_superuser))


class IsBuyer(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "BUYER")


class IsOrderAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.is_superuser or (request.user.role == "ADMIN" and request.user.is_staff)))


class IsBuyerOrOrderAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.role == "BUYER" or request.user.is_superuser or
                     (request.user.role == "ADMIN" and request.user.is_staff)))
from rest_framework.permissions import BasePermission, SAFE_METHODS


def has_role(user, *roles):
    return bool(user and user.is_authenticated and (user.role in roles or user.is_superuser))


class IsBuyer(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "BUYER")


class IsOrderAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.is_superuser or (request.user.role == "ADMIN" and request.user.is_staff)))


class IsBuyerOrOrderAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and
                    (request.user.role == "BUYER" or request.user.is_superuser or
                     (request.user.role == "ADMIN" and request.user.is_staff)))
