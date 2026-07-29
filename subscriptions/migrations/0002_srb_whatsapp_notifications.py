# Generated for SRB WhatsApp notifications.

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0001_initial"),
        ("tenants", "0002_salon_cr_number"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SRBWhatsAppConfig",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(choices=[("meta", "Meta WhatsApp Cloud API"), ("twilio", "Twilio WhatsApp")], default="meta", max_length=20)),
                ("meta_phone_number_id", models.CharField(blank=True, max_length=255)),
                ("meta_access_token", models.TextField(blank=True)),
                ("meta_template_name", models.CharField(default="srb_subscription_notice", max_length=255)),
                ("meta_template_language", models.CharField(default="ar", max_length=20)),
                ("twilio_account_sid", models.CharField(blank=True, max_length=255)),
                ("twilio_auth_token", models.CharField(blank=True, max_length=255)),
                ("twilio_from_whatsapp_number", models.CharField(blank=True, max_length=50)),
                ("default_country_code", models.CharField(default="966", max_length=8)),
                ("support_phone", models.CharField(blank=True, max_length=30)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="SRBWhatsAppNotificationLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("branch_id", models.IntegerField(blank=True, db_index=True, null=True)),
                ("branch_name", models.CharField(blank=True, max_length=255)),
                ("notification_type", models.CharField(choices=[("expired", "Expired subscription"), ("expiring_soon", "Expiring soon"), ("manual", "Manual message")], max_length=30)),
                ("provider", models.CharField(blank=True, max_length=20)),
                ("to_phone", models.CharField(max_length=30)),
                ("message_body", models.TextField()),
                ("template_name", models.CharField(blank=True, max_length=255)),
                ("template_language", models.CharField(blank=True, max_length=20)),
                ("variables", models.JSONField(blank=True, default=dict)),
                ("external_message_id", models.CharField(blank=True, max_length=255, null=True)),
                ("status", models.CharField(choices=[("QUEUED", "Queued"), ("SENT", "Sent"), ("FAILED", "Failed"), ("SKIPPED", "Skipped")], default="QUEUED", max_length=20)),
                ("error_message", models.TextField(blank=True)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("salon", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="srb_whatsapp_notifications", to="tenants.salon")),
                ("subscription", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="subscriptions.subscription")),
            ],
        ),
    ]
