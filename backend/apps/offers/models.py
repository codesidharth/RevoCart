import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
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


# ---------------------------------------------------------------------------
# Coupons, cashback and referrals (Phase 3-4). Business logic lives in services.py;
# these models only hold data + the database-level safety rules.
# ---------------------------------------------------------------------------


class Coupon(ScheduledModel):
    """A promo code customers type at checkout, e.g. DIWALI10."""

    class DiscountType(models.TextChoices):
        PERCENT = "PERCENT", "Percentage"
        FLAT = "FLAT", "Flat amount"

    code = models.CharField(max_length=30, unique=True, help_text="Saved in UPPERCASE")
    description = models.CharField(max_length=200, blank=True)
    discount_type = models.CharField(max_length=10, choices=DiscountType.choices)
    value = models.DecimalField(**MONEY, help_text="10 means 10% (PERCENT) or Rs 10 (FLAT)")
    max_discount = models.DecimalField(
        **MONEY, null=True, blank=True, help_text="Cap for PERCENT coupons; empty = no cap"
    )
    min_order_value = models.DecimalField(**MONEY, default=0)
    usage_limit = models.PositiveIntegerField(null=True, blank=True, help_text="Total uses; empty = unlimited")
    per_user_limit = models.PositiveIntegerField(default=1)
    used_count = models.PositiveIntegerField(default=0)
    is_public = models.BooleanField(default=False, help_text="Show on the /price 'active offers' list")

    class Meta(ScheduledModel.Meta):
        ordering = ["-created_at"]
        constraints = ScheduledModel.Meta.constraints + [
            models.CheckConstraint(condition=Q(value__gt=0), name="offers_coupon_value_positive"),
            models.CheckConstraint(
                condition=Q(discount_type="FLAT") | Q(value__lte=100),
                name="offers_coupon_percent_max_100",
            ),
            models.CheckConstraint(condition=Q(per_user_limit__gte=1), name="offers_coupon_per_user_min_1"),
            models.CheckConstraint(
                condition=Q(usage_limit__isnull=True) | Q(used_count__lte=F("usage_limit")),
                name="offers_coupon_not_overused",
            ),
        ]

    def __str__(self):
        return self.code

    def clean(self):
        # Uppercase BEFORE Django's unique check, so "diwali10" is caught as a duplicate of "DIWALI10".
        if self.code:
            self.code = self.code.strip().upper()
        super().clean()

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class CouponRedemption(TimeStampedModel):
    """History: which user used which coupon on which order (enforces per_user_limit)."""

    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="redemptions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="coupon_redemptions"
    )
    order_ref = models.CharField(max_length=64, help_text="M3 Order id (becomes a FK later)")
    discount_amount = models.DecimalField(**MONEY)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["coupon", "order_ref"], name="offers_one_use_of_coupon_per_order"),
        ]
        indexes = [models.Index(fields=["coupon", "user"], name="offers_redemption_coupon_user")]

    def __str__(self):
        return f"{self.coupon} on {self.order_ref}"


class CashbackRule(ScheduledModel):
    """Percentage of the order credited back to the buyer's wallet (pending until order completes)."""

    name = models.CharField(max_length=100)
    percent = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    max_cashback = models.DecimalField(**MONEY, null=True, blank=True, help_text="Empty = no cap")
    min_order_value = models.DecimalField(**MONEY, default=0)

    class Meta(ScheduledModel.Meta):
        ordering = ["-created_at"]
        constraints = ScheduledModel.Meta.constraints + [
            models.CheckConstraint(
                condition=Q(percent__gte=0) & Q(percent__lte=100), name="offers_cashback_percent_0_100"
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.percent}%)"


class ReferralCode(TimeStampedModel):
    """Each user's personal share code (created the first time they open their referral page)."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referral_code")
    code = models.CharField(max_length=12, unique=True)

    def __str__(self):
        return self.code


class Referral(TimeStampedModel):
    """'referrer invited referred'. The referrer is rewarded when the friend's first order completes."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"  # friend signed up, no completed order yet
        REWARDED = "REWARDED", "Rewarded"  # referrer has been credited

    referrer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="referrals_made")
    # OneToOne: a person can be referred only ONCE.
    referred = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="referred_by")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reward_amount = models.DecimalField(**MONEY, default=0)
    rewarded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(referrer=F("referred")), name="offers_referral_not_self"),
        ]

    def __str__(self):
        return f"{self.referrer} -> {self.referred} ({self.status})"
