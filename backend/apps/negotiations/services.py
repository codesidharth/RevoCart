"""Negotiation rules and the accepted-price lookup used by Orders."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from .models import Listing, Negotiation, Offer


MAX_ROUNDS = 3
OFFER_TTL = timedelta(hours=48)
PRICE_LOCK = timedelta(hours=12)

LIVE = (
    Negotiation.Status.OPEN,
    Negotiation.Status.COUNTERED,
)


def is_locked(listing):
    return listing.negotiations.filter(
        status=Negotiation.Status.ACCEPTED,
        locked_until__gt=timezone.now(),
    ).exists()


def expire_old(queryset):
    queryset.filter(
        status__in=LIVE,
        expires_at__lte=timezone.now(),
    ).update(status=Negotiation.Status.EXPIRED)


def _lock_listing(listing_id):
    listing = Listing.objects.select_for_update().filter(pk=listing_id).first()

    if listing is None:
        raise NotFound("Listing not found.")
    if listing.status != Listing.Status.ACTIVE:
        raise ValidationError("This listing is not active.")
    if is_locked(listing):
        raise ValidationError("A price is already locked on this listing.")

    return listing


def _get_for_party(negotiation_id, user):
    negotiation = (
        Negotiation.objects.select_related("listing")
        .filter(pk=negotiation_id)
        .first()
    )

    if negotiation is None or user.pk not in (
        negotiation.buyer_id,
        negotiation.listing.seller_id,
    ):
        raise NotFound("Negotiation not found.")

    return negotiation


def _require_live_and_my_turn(negotiation, user):
    if negotiation.status not in LIVE:
        raise ValidationError(f"Negotiation is {negotiation.status}.")
    if negotiation.expires_at <= timezone.now():
        raise ValidationError("This offer has expired.")
    if negotiation.last_offer_by_id == user.pk:
        raise ValidationError("Wait for the other person to respond.")


def place_bid(user, amount, listing_id=None, negotiation_id=None):
    existing = None
    if negotiation_id is not None:
        existing = _get_for_party(negotiation_id, user)
        listing_id = existing.listing_id
        expire_old(Negotiation.objects.filter(pk=existing.pk))

    with transaction.atomic():
        listing = _lock_listing(listing_id)
        negotiations = Negotiation.objects.select_for_update()

        if existing is not None:
            negotiation = negotiations.get(pk=existing.pk)
        else:
            if listing.seller_id == user.pk:
                raise ValidationError("You cannot bid on your own listing.")
            negotiation = negotiations.filter(listing=listing, buyer=user).first()

        if negotiation is None:
            negotiation = Negotiation(listing=listing, buyer=user)
        else:
            _require_live_and_my_turn(negotiation, user)

            if user.pk == negotiation.buyer_id:
                if negotiation.rounds >= MAX_ROUNDS:
                    raise ValidationError("3-round limit reached.")

                negotiation.rounds += 1
                negotiation.status = Negotiation.Status.OPEN
            else:
                negotiation.status = Negotiation.Status.COUNTERED

        negotiation.current_price = amount
        negotiation.last_offer_by = user
        negotiation.expires_at = timezone.now() + OFFER_TTL
        negotiation.save()

        Offer.objects.create(
            negotiation=negotiation,
            by=user,
            amount=amount,
        )

    return negotiation


def respond(user, negotiation_id, accept):
    existing = _get_for_party(negotiation_id, user)
    expire_old(Negotiation.objects.filter(pk=existing.pk))

    with transaction.atomic():
        if accept:
            _lock_listing(existing.listing_id)

        negotiation = Negotiation.objects.select_for_update().get(pk=existing.pk)
        _require_live_and_my_turn(negotiation, user)

        if accept:
            negotiation.status = Negotiation.Status.ACCEPTED
            negotiation.locked_until = timezone.now() + PRICE_LOCK
        else:
            negotiation.status = Negotiation.Status.REJECTED

        negotiation.save(update_fields=["status", "locked_until"])

    return negotiation


def get_accepted_price(negotiation_id, buyer):
    """Return this buyer's active locked price, or None."""
    return (
        Negotiation.objects.filter(
            pk=negotiation_id,
            buyer=buyer,
            status=Negotiation.Status.ACCEPTED,
            locked_until__gt=timezone.now(),
            listing__status=Listing.Status.ACTIVE,
        )
        .values_list("current_price", flat=True)
        .first()
    )
