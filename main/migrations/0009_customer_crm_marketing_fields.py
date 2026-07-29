from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("main", "0008_customer_profile_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="customer",
            name="gender",
            field=models.CharField(
                blank=True,
                choices=[("male", "Male"), ("female", "Female")],
                max_length=10,
                null=True,
                verbose_name="gender",
            ),
        ),
        migrations.AddField(
            model_name="customer",
            name="birth_date",
            field=models.DateField(blank=True, null=True, verbose_name="birth date"),
        ),
        migrations.AddField(
            model_name="customer",
            name="whatsapp_opt_out",
            field=models.BooleanField(blank=True, null=True, verbose_name="do not send marketing WhatsApp messages"),
        ),
    ]
