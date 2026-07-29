from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0006_notifications"),
    ]

    operations = [
        migrations.AlterField(
            model_name="srbwhatsapptemplate",
            name="notification_type",
            field=models.CharField(max_length=80),
        ),
    ]
