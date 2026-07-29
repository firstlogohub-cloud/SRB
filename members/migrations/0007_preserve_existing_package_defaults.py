from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("members", "0006_two_subscription_packages")]

    operations = [
        migrations.AlterField(
            model_name="package",
            name="access_level",
            field=models.CharField(blank=True, choices=[("basic", "Basic"), ("premium", "Premium")], default="basic", max_length=20, null=True),
        ),
        migrations.AlterField(model_name="package", name="secondary_price", field=models.DecimalField(blank=True, decimal_places=2, default=0, max_digits=10, null=True)),
        migrations.AlterField(model_name="package", name="show_on_picker", field=models.BooleanField(blank=True, default=True, null=True)),
        migrations.AlterField(model_name="package", name="is_featured", field=models.BooleanField(blank=True, default=False, null=True)),
        migrations.AlterField(model_name="package", name="sort_order", field=models.PositiveSmallIntegerField(blank=True, default=0, null=True)),
    ]
