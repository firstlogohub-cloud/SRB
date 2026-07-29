from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bookings", "0002_bookings_approval_status")]

    operations = [
        migrations.AlterField(
            model_name="bookings",
            name="approval_status",
            field=models.CharField(
                blank=True,
                choices=[
                    ("pending", "Pending"),
                    ("confirmed", "Confirmed"),
                    ("rejected", "Rejected"),
                ],
                db_index=True,
                default="pending",
                max_length=20,
                null=True,
                verbose_name="approval status",
            ),
        ),
    ]
