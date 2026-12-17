
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.products.models import (
    QualityInspectionTemplate,
    QualityInspectionCheckpoint,
)


CHECKPOINTS = [
    # 1. Physical condition
    ("PHY01", "Body condition", "Check the overall physical condition of the device."),
    ("PHY02", "Scratches", "Inspect the body for visible scratches."),
    ("PHY03", "Dents", "Inspect the body for dents or deformation."),
    ("PHY04", "Frame condition", "Check the device frame for damage."),

    # 2. Display
    ("DIS01", "Screen functionality", "Verify that the display works correctly."),
    ("DIS02", "Touch response", "Test touch response across the screen."),
    ("DIS03", "Dead pixels", "Inspect the display for dead or stuck pixels."),
    ("DIS04", "Brightness", "Test screen brightness adjustment."),

    # 3. Battery and charging
    ("BAT01", "Battery health", "Record the available battery health information."),
    ("BAT02", "Charging", "Verify that the device charges correctly."),
    ("BAT03", "Battery drain", "Check for abnormal battery drain."),
    ("BAT04", "Overheating", "Check for abnormal heating during operation."),

    # 4. Hardware and performance
    ("HWR01", "Processor performance", "Check basic device performance."),
    ("HWR02", "RAM functionality", "Verify that the device operates without memory-related errors."),
    ("HWR03", "Storage functionality", "Verify that internal storage is accessible."),
    ("HWR04", "Device boot", "Verify that the device starts and restarts correctly."),

    # 5. Connectivity
    ("CON01", "Wi-Fi", "Test Wi-Fi connectivity."),
    ("CON02", "Bluetooth", "Test Bluetooth connectivity."),
    ("CON03", "Mobile network", "Test supported mobile network connectivity."),
    ("CON04", "GPS", "Test location functionality where supported."),

    # 6. Camera and audio
    ("CAM01", "Front camera", "Test the front camera."),
    ("CAM02", "Rear camera", "Test the rear camera."),
    ("AUD01", "Microphone", "Test microphone recording."),
    ("AUD02", "Speaker", "Test speaker output."),

    # 7. Buttons and sensors
    ("SEN01", "Power button", "Test the power button."),
    ("SEN02", "Volume buttons", "Test the volume buttons."),
    ("SEN03", "Fingerprint sensor", "Test fingerprint sensor where available."),
    ("SEN04", "Proximity sensor", "Test proximity sensor where available."),

    # 8. Software and security
    ("SFT01", "Operating system", "Verify normal operating system functionality."),
    ("SFT02", "Factory reset", "Verify that the device can be reset appropriately."),
    ("SFT03", "IMEI verification", "Verify the device IMEI where applicable."),
    ("SFT04", "Account lock check", "Verify that no previous-owner account lock remains."),
]


class Command(BaseCommand):
    help = "Create the default 32-point RevoCart QC checklist."

    @transaction.atomic
    def handle(self, *args, **options):
        template, created = QualityInspectionTemplate.objects.get_or_create(
            name="RevoCart Refurbished Device QC",
            version=1,
            defaults={
                "description": (
                    "Configurable 32-point quality inspection checklist "
                    "for refurbished electronic devices."
                ),
                "expected_checkpoint_count": 32,
                "is_active": True,
            },
        )

        for sequence, (code, name, description) in enumerate(
            CHECKPOINTS, start=1
        ):
            QualityInspectionCheckpoint.objects.update_or_create(
                template=template,
                code=code,
                defaults={
                    "name": name,
                    "description": description,
                    "sequence": sequence,
                    "is_mandatory": True,
                },
            )

        actual_count = template.checkpoints.count()

        self.stdout.write(
            self.style.SUCCESS(
                f"QC template {'created' if created else 'updated'}: "
                f"{template.name} v{template.version}"
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Total checkpoints in template: {actual_count}"
            )
        )

        if actual_count != 32:
            self.stdout.write(
                self.style.WARNING(
                    "Expected 32 checkpoints. Please verify the template."
                )
            )
