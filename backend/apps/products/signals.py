
import logging

from django.db import transaction
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from apps.products.models import (
    Product,
    ProductSpecification,
    WishlistItem,
    WishlistNotification,
)

from apps.products.services.product_search import (
    index_product,
    delete_product_from_index,
)


logger = logging.getLogger(__name__)


# ============================================================
# OPENSEARCH SYNCHRONIZATION
# ============================================================

def sync_product_to_opensearch(product_id):
    try:
        product = (
            Product.objects
            .select_related("brand", "category")
            .prefetch_related("specifications")
            .get(id=product_id)
        )

        index_product(product)

        logger.info(
            "Product %s synchronized with OpenSearch.",
            product_id,
        )

    except Product.DoesNotExist:
        delete_product_from_index(product_id)

    except Exception:
        logger.exception(
            "Failed to synchronize product %s with OpenSearch.",
            product_id,
        )


def remove_product_from_opensearch(product_id):
    try:
        delete_product_from_index(product_id)

        logger.info(
            "Product %s removed from OpenSearch.",
            product_id,
        )

    except Exception:
        logger.exception(
            "Failed to remove product %s from OpenSearch.",
            product_id,
        )


# ============================================================
# WISHLIST NOTIFICATION GENERATION
# ============================================================

def notify_wishlist_price_drop(product_id, previous_price, new_price):
    if previous_price is None or new_price is None:
        return

    if new_price >= previous_price:
        return

    wishlist_items = WishlistItem.objects.filter(
        product_id=product_id
    ).select_related("product", "wishlist__user")

    for item in wishlist_items:
        try:
            WishlistNotification.objects.create(
                user=item.wishlist.user,
                wishlist_item=item,
                notification_type=(
                    WishlistNotification.NotificationType.PRICE_DROP
                ),
                title="Price Drop Alert",
                message=(
                    f"The price of {item.product.name} has decreased "
                    f"from ₹{previous_price} to ₹{new_price}."
                ),
                previous_price=previous_price,
                new_price=new_price,
            )
        except Exception:
            logger.exception(
                "Failed to create price-drop notification "
                "for wishlist item %s.",
                item.pk,
            )


def notify_wishlist_back_in_stock(product_id):
    wishlist_items = WishlistItem.objects.filter(
        product_id=product_id
    ).select_related("product", "wishlist__user")

    for item in wishlist_items:
        try:
            WishlistNotification.objects.create(
                user=item.wishlist.user,
                wishlist_item=item,
                notification_type=(
                    WishlistNotification.NotificationType.BACK_IN_STOCK
                ),
                title="Product Back in Stock",
                message=(
                    f"{item.product.name} is now available again."
                ),
            )
        except Exception:
            logger.exception(
                "Failed to create back-in-stock notification "
                "for wishlist item %s.",
                item.pk,
            )


def process_product_update(product_id, previous_price, previous_stock):
    """
    Compare the previous and current product state.
    Generate notifications when wishlist products become cheaper
    or return to stock.
    """

    try:
        product = Product.objects.get(pk=product_id)

        if (
            previous_price is not None
            and product.price < previous_price
        ):
            notify_wishlist_price_drop(
                product_id,
                previous_price,
                product.price,
            )

        if previous_stock <= 0 and product.stock_quantity > 0:
            notify_wishlist_back_in_stock(product_id)

    except Product.DoesNotExist:
        return

    except Exception:
        logger.exception(
            "Failed to process wishlist changes for product %s.",
            product_id,
        )


# ============================================================
# PRODUCT SIGNALS
# ============================================================

@receiver(post_save, sender=Product)
def product_saved(sender, instance, created, **kwargs):
    product_id = instance.pk

    if not created:
        previous_price = getattr(
            instance,
            "_previous_price",
            None,
        )
        previous_stock = getattr(
            instance,
            "_previous_stock",
            0,
        )

        transaction.on_commit(
            lambda: process_product_update(
                product_id,
                previous_price,
                previous_stock,
            )
        )

    transaction.on_commit(
        lambda: sync_product_to_opensearch(product_id)
    )


@receiver(post_delete, sender=Product)
def product_deleted(sender, instance, **kwargs):
    product_id = instance.pk

    transaction.on_commit(
        lambda: remove_product_from_opensearch(product_id)
    )


# ============================================================
# TRACK PREVIOUS PRODUCT VALUES
# ============================================================

@receiver(post_save, sender=Product)
def product_values_tracking(sender, instance, created, **kwargs):
    """
    Store current values after saving for the next update.

    Note: pre_save below captures the previous database values.
    """

    instance._previous_price = instance.price
    instance._previous_stock = instance.stock_quantity


from django.db.models.signals import pre_save


@receiver(pre_save, sender=Product)
def capture_previous_product_values(sender, instance, **kwargs):
    if not instance.pk:
        instance._previous_price = None
        instance._previous_stock = 0
        return

    try:
        previous = Product.objects.only(
            "price",
            "stock_quantity",
        ).get(pk=instance.pk)

        instance._previous_price = previous.price
        instance._previous_stock = previous.stock_quantity

    except Product.DoesNotExist:
        instance._previous_price = None
        instance._previous_stock = 0


# ============================================================
# PRODUCT SPECIFICATION SIGNALS
# ============================================================

@receiver(post_save, sender=ProductSpecification)
def product_specification_saved(sender, instance, created, **kwargs):
    product_id = instance.product_id

    transaction.on_commit(
        lambda: sync_product_to_opensearch(product_id)
    )


@receiver(post_delete, sender=ProductSpecification)
def product_specification_deleted(sender, instance, **kwargs):
    product_id = instance.product_id

    transaction.on_commit(
        lambda: sync_product_to_opensearch(product_id)
    )
