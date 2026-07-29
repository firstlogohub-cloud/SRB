from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0012_add_srb_automation_send_date")]

    operations = [
        migrations.AlterField(
            model_name="payments",
            name="metadata",
            field=models.JSONField(blank=True, default=dict, null=True),
        ),
        migrations.AlterField(
            model_name="payments",
            name="payment_method",
            field=models.CharField(
                blank=True,
                choices=[
                    ("card", "Card"),
                    ("mada", "Mada"),
                    ("tabby", "Tabby"),
                    ("tamara", "Tamara"),
                    ("apple_pay", "Apple Pay"),
                    ("stc_pay", "STC Pay"),
                    ("bank_transfer", "Bank transfer"),
                ],
                default="bank_transfer",
                max_length=30,
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name="payments",
            name="status",
            field=models.CharField(
                blank=True,
                choices=[
                    ("pending_review", "Pending review"),
                    ("pending_gateway", "Pending gateway"),
                    ("paid", "Paid"),
                    ("rejected", "Rejected"),
                ],
                db_index=True,
                default="pending_review",
                max_length=30,
                null=True,
            ),
        ),
    ]
