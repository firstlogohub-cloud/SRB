from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0013_preserve_existing_payment_defaults")]

    operations = [
        migrations.AlterField(model_name="srbwhatsappnotificationlog", name="attempt_count", field=models.PositiveSmallIntegerField(blank=True, default=0, null=True)),
        migrations.AlterField(model_name="srbwhatsappnotificationlog", name="is_automatic", field=models.BooleanField(blank=True, default=False, null=True)),
        migrations.AlterField(model_name="srbwhatsappnotificationlog", name="is_test", field=models.BooleanField(blank=True, default=False, null=True)),
        migrations.AlterField(model_name="srbwhatsappnotificationlog", name="provider_response", field=models.JSONField(blank=True, default=dict, null=True)),
        migrations.AlterField(model_name="srbwhatsapptemplate", name="is_deleted", field=models.BooleanField(blank=True, default=False, null=True)),
        migrations.AlterField(model_name="srbwhatsapptemplate", name="variables", field=models.JSONField(blank=True, default=list, null=True)),
    ]
