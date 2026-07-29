from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0008_payment_review_fields"),
    ]

    operations = [
        migrations.AlterField(
            model_name="payments",
            name="payment_method",
            field=models.CharField(
                choices=[
                    ("card", "Card"),
                    ("mada", "Mada"),
                    ("tabby", "Tabby"),
                    ("tamara", "Tamara"),
                    ("apple_pay", "Apple Pay"),
                    ("stc_pay", "STC Pay"),
                    ("bank_transfer", "Bank transfer"),
                ],
                blank=True,
                null=True,
                max_length=30,
            ),
        ),
    ]
