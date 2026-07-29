# Generated manually for the local subscription plan workflow.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0002_salon_cr_number"),
    ]

    operations = [
        migrations.AddField(
            model_name="salon",
            name="subscription_plan",
            field=models.CharField(
                blank=True,
                choices=[("basic", "Basic"), ("premium", "Premium")],
                max_length=20,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="salon",
            name="trial_days",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="salon",
            name="crm_enabled",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="salon",
            name="booking_enabled",
            field=models.BooleanField(blank=True, null=True),
        ),
    ]
