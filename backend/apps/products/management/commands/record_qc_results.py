
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.products.models import ProductInspection, InspectionResult


class Command(BaseCommand):
    help = "Interactively record QC checkpoint results."

    def add_arguments(self, parser):
        parser.add_argument(
            "inspection_id",
            type=str,
            help="UUID of the product inspection",
        )

    def handle(self, *args, **options):
        inspection_id = options["inspection_id"]

        try:
            inspection = ProductInspection.objects.get(
                id=inspection_id
            )
        except ProductInspection.DoesNotExist:
            raise CommandError("Inspection not found.")

        if inspection.status != ProductInspection.Status.IN_PROGRESS:
            raise CommandError(
                f"Inspection is {inspection.status}. "
                "Only IN_PROGRESS inspections accept results."
            )

        checkpoints = inspection.template.checkpoints.all()

        self.stdout.write(
            self.style.SUCCESS(
                f"\nQC Inspection: {inspection.product.name}"
            )
        )
        self.stdout.write(
            f"Inspection ID: {inspection.id}"
        )
        self.stdout.write(
            f"Total checkpoints: {checkpoints.count()}"
        )
        self.stdout.write(
            "\nEnter P = PASS, F = FAIL, N = NOT APPLICABLE"
        )
        self.stdout.write("Enter Q to stop and save progress.\n")

        for checkpoint in checkpoints:
            existing = InspectionResult.objects.filter(
                inspection=inspection,
                checkpoint=checkpoint,
            ).first()

            if existing:
                self.stdout.write(
                    self.style.WARNING(
                        f"Skipping {checkpoint.code}: "
                        f"already recorded as {existing.result}"
                    )
                )
                continue

            self.stdout.write(
                f"\n{checkpoint.sequence}. "
                f"{checkpoint.code} - {checkpoint.name}"
            )
            self.stdout.write(checkpoint.description)

            while True:
                choice = input(
                    "Result [P/F/N/Q]: "
                ).strip().upper()

                if choice == "Q":
                    self.stdout.write(
                        self.style.WARNING(
                            "Stopped. Previously saved results are retained."
                        )
                    )
                    return

                result_map = {
                    "P": InspectionResult.Result.PASS,
                    "F": InspectionResult.Result.FAIL,
                    "N": InspectionResult.Result.NOT_APPLICABLE,
                }

                if choice in result_map:
                    break

                self.stdout.write(
                    self.style.ERROR(
                        "Invalid choice. Enter P, F, N, or Q."
                    )
                )

            notes = input("Notes (optional): ").strip()

            with transaction.atomic():
                InspectionResult.objects.create(
                    inspection=inspection,
                    checkpoint=checkpoint,
                    result=result_map[choice],
                    notes=notes,
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Saved {checkpoint.code}: "
                    f"{result_map[choice]}"
                )
            )

        total = inspection.results.count()

        self.stdout.write("\n" + "=" * 45)
        self.stdout.write(
            self.style.SUCCESS(
                f"QC entry session finished. Results recorded: "
                f"{total}/{checkpoints.count()}"
            )
        )
        self.stdout.write("=" * 45)

