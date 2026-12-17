# Mounted by config/urls.py as:  path("api/offers/", include("apps.offers.urls"))
from django.urls import path

from . import views

urlpatterns = [
    path("active/", views.ActiveOffersView.as_view(), name="offers-active"),
    path("coupons/validate/", views.CouponValidateView.as_view(), name="coupon-validate"),
    path("referral/", views.ReferralView.as_view(), name="referral"),
    path("referral/apply/", views.ReferralApplyView.as_view(), name="referral-apply"),
]
