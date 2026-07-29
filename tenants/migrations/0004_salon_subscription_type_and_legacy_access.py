from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0003_salon_plan_features"),
    ]

    operations = [
        migrations.AddField(
            model_name="salon",
            name="subscription_type",
            field=models.CharField(
                blank=True,
                choices=[
                    ("monthly", "Monthly subscription"),
                    ("secondary", "Secondary subscription"),
                ],
                max_length=20,
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name="salon",
            name="subscription_plan",
            field=models.CharField(
                blank=True,
                choices=[("basic", "Basic"), ("premium", "Premium")],
                max_length=20,
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name="salon",
            name="trial_days",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="salon",
            name="crm_enabled",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="salon",
            name="booking_enabled",
            field=models.BooleanField(blank=True, null=True),
        ),
    ]
