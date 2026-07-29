# Generated manually for richer customer profiles.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("main", "0007_auto_20260205_1608"),
    ]

    operations = [
        migrations.AddField(
            model_name="customer",
            name="customer_level",
            field=models.CharField(
                choices=[
                    ("regular", "Regular"),
                    ("vip", "VIP"),
                    ("follow_up", "Needs follow-up"),
                ],
                null=True,
                blank=True,
                max_length=20,
                verbose_name="customer level",
            ),
        ),
        migrations.AddField(
            model_name="customer",
            name="tags",
            field=models.CharField(blank=True, max_length=255, null=True, verbose_name="tags"),
        ),
        migrations.AddField(
            model_name="customer",
            name="notes",
            field=models.TextField(blank=True, null=True, verbose_name="notes"),
        ),
    ]
