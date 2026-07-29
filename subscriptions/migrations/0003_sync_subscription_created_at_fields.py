# Generated to keep subscription models in sync with their current fields.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0002_srb_whatsapp_notifications"),
    ]

    operations = [
        migrations.AlterField(
            model_name="payments",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, null=True),
        ),
        migrations.AlterField(
            model_name="subscription",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, null=True),
        ),
    ]
