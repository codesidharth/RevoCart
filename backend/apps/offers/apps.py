from django.apps import AppConfig


class OffersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.offers"

    def ready(self):
        # Connect the homepage cache-clearing signals once Django has loaded all models.
        from . import signals  # noqa: F401
