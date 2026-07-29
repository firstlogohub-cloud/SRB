from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0007_flexible_srb_whatsapp_template_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="payments",
            name="card_brand",
            field=models.CharField(blank=True, null=True, max_length=30),
        ),
        migrations.AddField(
            model_name="payments",
            name="card_last4",
            field=models.CharField(blank=True, null=True, max_length=4),
        ),
        migrations.AddField(
            model_name="payments",
            name="metadata",
            field=models.JSONField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="payments",
            name="payment_method",
            field=models.CharField(
                choices=[
                    ("card", "Card"),
                    ("mada", "Mada"),
                    ("tabby", "Tabby"),
                    ("tamara", "Tamara"),
                    ("bank_transfer", "Bank transfer"),
                ],
                blank=True,
                null=True,
                max_length=30,
            ),
        ),
        migrations.AddField(
            model_name="payments",
            name="receipt_file",
            field=models.FileField(blank=True, null=True, upload_to="subscription_receipts"),
        ),
        migrations.AddField(
            model_name="payments",
            name="reference",
            field=models.CharField(blank=True, null=True, max_length=255),
        ),
        migrations.AddField(
            model_name="payments",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending_review", "Pending review"),
                    ("pending_gateway", "Pending gateway"),
                    ("paid", "Paid"),
                    ("rejected", "Rejected"),
                ],
                db_index=True,
                blank=True,
                null=True,
                max_length=30,
            ),
        ),
    ]
