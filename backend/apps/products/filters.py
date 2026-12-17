
from decimal import Decimal, InvalidOperation

from rest_framework.filters import BaseFilterBackend

from .models import Product


class ProductFilterBackend(BaseFilterBackend):
    """
    Filter products using query parameters.

    Supported:
    category, brand, min_price, max_price,
    condition, grade, ram, storage,
    featured, ordering
    """

    def filter_queryset(self, request, queryset, view):
        params = request.query_params

        # Only show active products in the public catalog.
        queryset = queryset.filter(
            status=Product.Status.ACTIVE
        )

        category = params.get("category")
        if category:
            queryset = queryset.filter(
                category__slug=category
            )

        brand = params.get("brand")
        if brand:
            queryset = queryset.filter(
                brand__slug=brand
            )

        condition = params.get("condition")
        if condition in Product.Condition.values:
            queryset = queryset.filter(
                condition=condition
            )

        grade = params.get("grade")
        if grade in Product.Grade.values:
            queryset = queryset.filter(
                grade=grade
            )

        min_price = params.get("min_price")
        if min_price:
            try:
                value = Decimal(min_price)
                if value >= 0:
                    queryset = queryset.filter(price__gte=value)
            except InvalidOperation:
                pass

        max_price = params.get("max_price")
        if max_price:
            try:
                value = Decimal(max_price)
                if value >= 0:
                    queryset = queryset.filter(price__lte=value)
            except InvalidOperation:
                pass

        ram = params.get("ram")
        if ram:
            try:
                queryset = queryset.filter(
                    specifications__ram_gb=int(ram)
                )
            except ValueError:
                pass

        storage = params.get("storage")
        if storage:
            try:
                queryset = queryset.filter(
                    specifications__storage_gb=int(storage)
                )
            except ValueError:
                pass

        featured = params.get("featured")
        if featured in ["true", "false"]:
            queryset = queryset.filter(
                is_featured=(featured == "true")
            )

        ordering = params.get("ordering")

        allowed_ordering = {
            "price",
            "-price",
            "created_at",
            "-created_at",
            "name",
            "-name",
        }

        if ordering in allowed_ordering:
            queryset = queryset.order_by(ordering)

        return queryset
