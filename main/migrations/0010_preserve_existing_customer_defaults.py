from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("main", "0009_customer_crm_marketing_fields")]

    operations = [
        migrations.AlterField(
            model_name="customer",
            name="customer_level",
            field=models.CharField(
                blank=True,
                choices=[
                    ("regular", "Regular"),
                    ("vip", "VIP"),
                    ("follow_up", "Needs follow-up"),
                ],
                default="regular",
                max_length=20,
                null=True,
                verbose_name="customer level",
            ),
        ),
        migrations.AlterField(
            model_name="customer",
            name="whatsapp_opt_out",
            field=models.BooleanField(
                blank=True,
                default=False,
                null=True,
                verbose_name="do not send marketing WhatsApp messages",
            ),
        ),
    ]
