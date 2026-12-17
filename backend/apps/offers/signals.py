"""Clear the homepage cache whenever staff save or delete any homepage item."""

from django.db.models.signals import post_delete, post_save

from .home import invalidate_home_layout
from .models import BrandShortcut, CategoryHighlight, DealOfDay, FlashSale, HeroBanner, TradeInPromo

HOME_MODELS = [HeroBanner, FlashSale, DealOfDay, BrandShortcut, CategoryHighlight, TradeInPromo]


def _on_home_item_changed(sender, **kwargs):
    invalidate_home_layout()


for _model in HOME_MODELS:
    # dispatch_uid stops the same handler being connected twice if this module is imported again.
    post_save.connect(_on_home_item_changed, sender=_model, dispatch_uid=f"home_cache_save_{_model.__name__}")
    post_delete.connect(_on_home_item_changed, sender=_model, dispatch_uid=f"home_cache_delete_{_model.__name__}")
