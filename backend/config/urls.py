from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),  # Django's built-in admin (dev tool)
    path("api/auth/", include("apps.authentication.urls")),
    path("api/users/", include("apps.authentication.user_urls")),
    path("api/kyc/", include("apps.kyc.urls")),
    path("api/admin/kyc/", include("apps.kyc.admin_urls")),
    path("api/admin/reports/", include("apps.analytics.urls")),
    path("api/", include("apps.products.urls")),
    path("api/", include("apps.orders.urls")),
   
    # Teammates: add your include() lines here by asking Sidharth (or via PR to him).
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
