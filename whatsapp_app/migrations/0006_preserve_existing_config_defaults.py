from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("whatsapp_app", "0005_alter_whatsappcampaign_segment")]

    operations = [
        migrations.AlterField(
            model_name="whatsappbusinessconfig",
            name="cartat_text_endpoint",
            field=models.CharField(blank=True, default="https://api.cartat.net/message/text", max_length=255, null=True),
        ),
        migrations.AlterField(
            model_name="whatsappbusinessconfig",
            name="provider",
            field=models.CharField(blank=True, choices=[("cartat", "Cartat WhatsApp"), ("meta", "Meta WhatsApp Cloud API")], default="cartat", max_length=20, null=True),
        ),
    ]
