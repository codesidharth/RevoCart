from django.db.models import F
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .errors import CouponError
from .home import get_home_layout
from .models import CashbackRule, FlashSale
from .serializers import (
    CashbackRuleSerializer,
    CouponValidateInputSerializer,
    FlashSaleSerializer,
    PublicCouponSerializer,
    ReferralApplyInputSerializer,
    ReferralStatsSerializer,
    money_field,
)


class HomeLayoutView(APIView):
    """
    GET /api/home/layout/  -> all 9 homepage sections (public, Redis-cached for 60 s).
    """

    permission_classes = [AllowAny]
    # No authentication at all on public endpoints: if the frontend sends an EXPIRED token,
    # JWT authentication would answer 401 even though the page is public. Skipping it avoids that.
    authentication_classes = []

    def get(self, request):
        return Response(get_home_layout(request))


class ActiveOffersView(APIView):
    """
    GET /api/offers/active/  -> public coupons, cashback rules and running flash sales
    (the "active offers" block on Sangamesh's /price page). Public, no login.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        ctx = {"request": request}
        flash_sales = FlashSale.objects.live().filter(sold_count__lt=F("stock_limit"))
        return Response(
            {
                "promo_codes": PublicCouponSerializer(services.public_coupons(), many=True).data,
                "cashback_rules": CashbackRuleSerializer(CashbackRule.objects.live(), many=True).data,
                "flash_sales": FlashSaleSerializer(flash_sales, many=True, context=ctx).data,
            }
        )


class CouponValidateView(APIView):
    """
    POST /api/offers/coupons/validate/   {"code": "DIWALI10", "order_total": 25000}

    Preview for the checkout "Apply" button. Nothing is used up (checkout calls
    services.redeem_coupon for that). Always 200 with a "valid" flag, so the UI can
    show the message next to the coupon box.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        inp = CouponValidateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        code = inp.validated_data["code"].strip().upper()
        total = inp.validated_data["order_total"]
        money = money_field()
        try:
            quote = services.validate_coupon(request.user, code, total)
        except CouponError as err:
            return Response(
                {"valid": False, "code": code, "error_code": err.code, "message": err.message,
                 "discount": 0, "final_total": money.to_representation(total)}
            )
        return Response(
            {
                "valid": True,
                "code": code,
                "discount": money.to_representation(quote.discount),
                "final_total": money.to_representation(quote.final_total),
                "message": f"Coupon applied: you save Rs {quote.discount}.",
            }
        )


class ReferralView(APIView):
    """GET /api/offers/referral/  -> my referral code (created on first call) + how many friends joined."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(ReferralStatsSerializer(services.referral_stats(request.user)).data)


class ReferralApplyView(APIView):
    """POST /api/offers/referral/apply/  {"code": "AB12CD34"}  -> a new user enters a friend's code."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        inp = ReferralApplyInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        services.apply_referral_code(request.user, inp.validated_data["code"])
        return Response(
            {"detail": "Referral code applied. Your friend is rewarded when your first order completes."},
            status=status.HTTP_201_CREATED,
        )
