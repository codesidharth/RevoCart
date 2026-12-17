from django.core.validators import MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("negotiations", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="listing",
            name="accessories",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="listing",
            name="flaws",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="listing",
            name="fulfillment_mode",
            field=models.CharField(
                choices=[
                    ("SHIPPING", "Direct shipping"),
                    ("STORE_DROP_OFF", "Store drop-off"),
                    ("SAFE_MEETUP", "Safe hub meetup"),
                ],
                default="SHIPPING",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="listing",
            name="imei",
            field=models.CharField(blank=True, max_length=15),
        ),
        migrations.AddField(
            model_name="listing",
            name="photo_back",
            field=models.ImageField(blank=True, upload_to="listings/"),
        ),
        migrations.AddField(
            model_name="listing",
            name="photo_front",
            field=models.ImageField(blank=True, upload_to="listings/"),
        ),
        migrations.AddField(
            model_name="listing",
            name="photo_imei",
            field=models.ImageField(blank=True, upload_to="listings/imei/"),
        ),
        migrations.AddField(
            model_name="listing",
            name="photo_sides",
            field=models.ImageField(blank=True, upload_to="listings/"),
        ),
        migrations.AddField(
            model_name="listing",
            name="variant",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AlterField(
            model_name="listing",
            name="age_months",
            field=models.PositiveIntegerField(
                validators=[MinValueValidator(0)],
            ),
        ),
        migrations.AlterField(
            model_name="listing",
            name="asking_price",
            field=models.DecimalField(
                max_digits=10,
                decimal_places=2,
                validators=[MinValueValidator(1)],
            ),
        ),
        migrations.AlterField(
            model_name="listing",
            name="mrp",
            field=models.DecimalField(
                max_digits=10,
                decimal_places=2,
                validators=[MinValueValidator(1)],
            ),
        ),
        migrations.AlterField(
            model_name="negotiation",
            name="current_price",
            field=models.DecimalField(
                max_digits=10,
                decimal_places=2,
                validators=[MinValueValidator(1)],
            ),
        ),
        migrations.AlterField(
            model_name="offer",
            name="amount",
            field=models.DecimalField(
                max_digits=10,
                decimal_places=2,
                validators=[MinValueValidator(1)],
            ),
        ),
    ]
