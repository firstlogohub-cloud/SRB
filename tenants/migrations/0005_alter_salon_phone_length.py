from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0004_salon_subscription_type_and_legacy_access"),
    ]

    operations = [
        migrations.AlterField(
            model_name="salon",
            name="phone",
            field=models.CharField(max_length=20),
        ),
    ]
