import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

# All money fields use Decimal (never float) so rupee amounts never get rounding errors.
MONEY = dict(max_digits=10, decimal_places=2)

MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB upload limit keeps the homepage fast


def offer_image_path(instance, filename):
    """media/offers/<table>/<random>.jpg - random name so files never clash or get guessed."""
    ext = filename.rsplit(".", 1)[-1].lower()
    return f"offers/{instance._meta.model_name}/{uuid.uuid4().hex}.{ext}"


# ---------------------------------------------------------------------------
# Abstract base classes (abstract = True -> no table of their own; children copy the fields)
# ---------------------------------------------------------------------------


class TimeStampedModel(models.Model):
    """UUID id + created/updated times, same style as apps.authentication / apps.kyc."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ScheduledQuerySet(models.QuerySet):
    def live(self):
        """Switched on AND already started AND (no end date OR not ended yet)."""
        now = timezone.now()
        return self.filter(is_active=True, starts_at__lte=now).filter(
            Q(ends_at__isnull=True) | Q(ends_at__gt=now)
        )


class ScheduledModel(TimeStampedModel):
    """Anything an admin can switch on/off and schedule for a time window."""

    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)  # empty = runs until switched off

    objects = ScheduledQuerySet.as_manager()

    class Meta:
        abstract = True
        constraints = [
            # Database-level guard: Postgres itself refuses an end time before the start time.
            models.CheckConstraint(
                condition=Q(ends_at__isnull=True) | Q(ends_at__gt=F("starts_at")),
                name="%(app_label)s_%(class)s_end_after_start",
            )
        ]

    def clean(self):
        # Friendly error message in Django admin / serializers (the constraint is the hard guard).
        super().clean()
        if self.ends_at and self.starts_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "End time must be after start time."})


class HomeSectionItem(ScheduledModel):
    """
    One card/tile shown in a homepage section. Lower display_order = shown first.
    Every item needs an uploaded picture (image is required).
    """

    display_order = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to=offer_image_path, verbose_name="upload image")

    class Meta(ScheduledModel.Meta):
        abstract = True
        ordering = ["display_order", "-created_at"]
        constraints = ScheduledModel.Meta.constraints + [
            # Database-level guard: even code that skips the admin form can't save a row
            # without a picture (an ImageField with no file is stored as "").
            models.CheckConstraint(
                condition=~Q(image=""),
                name="%(app_label)s_%(class)s_has_image",
            )
        ]

    def clean(self):
        # Collect errors from the parent (end-after-start) and ours, then show them together.
        errors = {}
        try:
            super().clean()
        except ValidationError as exc:
            errors.update(exc.message_dict)

        # _committed is False only for a file that was just uploaded (not yet saved),
        # so we only check size on new uploads and never re-read old files from disk.
        if self.image and not getattr(self.image, "_committed", True):
            if self.image.size > MAX_IMAGE_BYTES:
                errors["image"] = ["Image must be 2 MB or smaller."]

        if errors:
            raise ValidationError(errors)


# ---------------------------------------------------------------------------
# Homepage section tables (GET /api/home/layout/ will read these)
# ---------------------------------------------------------------------------


class HeroBanner(HomeSectionItem):
    """Section 1 - big sliding banners at the top of the homepage."""

    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=200, blank=True)
    # CharField, not URLField: holds in-app paths like "/buy?brand=apple"
    link_url = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return self.title


class FlashSale(HomeSectionItem):
    """Section 2 - limited-time, limited-stock sale with a countdown."""

    title = models.CharField(max_length=150)
    # M3 Product id as text until Bhavesh's Product model exists; becomes a ForeignKey later.
    product_ref = models.CharField(max_length=64, help_text="M3 Product id (becomes a FK later)")
    original_price = models.DecimalField(**MONEY)
    sale_price = models.DecimalField(**MONEY)
    stock_limit = models.PositiveIntegerField()
    sold_count = models.PositiveIntegerField(default=0)
    # Overrides the optional parent field: a flash sale MUST end (the frontend shows a countdown).
    ends_at = models.DateTimeField()

    class Meta(HomeSectionItem.Meta):
        constraints = HomeSectionItem.Meta.constraints + [
            models.CheckConstraint(
                condition=Q(sale_price__lt=F("original_price")),
                name="offers_flashsale_price_below_original",
            ),
            models.CheckConstraint(
                condition=Q(sold_count__lte=F("stock_limit")),
                name="offers_flashsale_not_oversold",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def remaining_stock(self):
        return self.stock_limit - self.sold_count


class DealOfDay(HomeSectionItem):
    """Section 3 - discounted products for a single day."""

    title = models.CharField(max_length=150)
    product_ref = models.CharField(max_length=64, help_text="M3 Product id (becomes a FK later)")
    original_price = models.DecimalField(**MONEY)
    deal_price = models.DecimalField(**MONEY)

    class Meta(HomeSectionItem.Meta):
        verbose_name = "deal of the day"
        verbose_name_plural = "deals of the day"
        constraints = HomeSectionItem.Meta.constraints + [
            models.CheckConstraint(
                condition=Q(deal_price__lt=F("original_price")),
                name="offers_dealofday_price_below_original",
            ),
        ]

    def __str__(self):
        return self.title


class BrandShortcut(HomeSectionItem):
    """Section 4 - row of brand logos (Apple, Samsung...) linking to filtered catalog."""

    name = models.CharField(max_length=60)
    # Same inherited field, just labelled "logo" in admin.
    image = models.ImageField(upload_to=offer_image_path, verbose_name="upload logo")
    link_url = models.CharField(max_length=300)

    def __str__(self):
        return self.name


class CategoryHighlight(HomeSectionItem):
    """Section 5 - category tiles (Phones, Laptops...) linking to the catalog."""

    name = models.CharField(max_length=60)
    tagline = models.CharField(max_length=120, blank=True)
    link_url = models.CharField(max_length=300)

    def __str__(self):
        return self.name


class TradeInPromo(HomeSectionItem):
    """Section 8 - promo pushing users to trade in / sell their old device."""

    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    bonus_amount = models.DecimalField(**MONEY)  # e.g. "+Rs 1,000 extra on trade-in"
    link_url = models.CharField(max_length=300, default="/sell")

    def __str__(self):
        return self.title
