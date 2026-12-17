
from django.core.management.base import BaseCommand, CommandError

from apps.products.models import Product
from apps.products.services.product_search import (
    create_product_index,
    index_product,
)


class Command(BaseCommand):
    help = "Index existing RevoCart products in OpenSearch."

    def handle(self, *args, **options):
        try:
            create_product_index()

            products = Product.objects.select_related(
                "brand",
                "category",
            ).prefetch_related("specifications")

            count = 0

            for product in products:
                index_product(product)
                count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"Successfully indexed {count} products."
                )
            )

        except Exception as exc:
            raise CommandError(
                f"Product indexing failed: {exc}"
            ) from exc
