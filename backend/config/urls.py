from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/auth/", include("apps.authentication.urls")),
    path("api/users/", include("apps.authentication.user_urls")),
    path("api/kyc/", include("apps.kyc.urls")),
    path("api/admin/kyc/", include("apps.kyc.admin_urls")),
    path("api/admin/reports/", include("apps.analytics.urls")),

    # Module 2: Offers, homepage and wallet
    path("api/offers/", include("apps.offers.urls")),
    path("api/home/", include("apps.offers.home_urls")),
    path("api/wallet/", include("apps.wallet.urls")),
    # Modules 4 and 5: Negotiations and Repairs
    path("api/negotiations/", include("apps.negotiations.urls")),
    path("api/repairs/", include("apps.repairs.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
