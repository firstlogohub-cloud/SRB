# Generated for SRB WhatsApp template management.

from django.db import migrations, models


DEFAULT_TEMPLATES = [
    (
        "welcome_new_subscription",
        "new_subscription",
        "ترحيب باشتراك جديد",
        (
            "مرحباً {salon_name}، نرحب بك في SRB. تم تفعيل اشتراك فرع {branch_name} "
            "حتى تاريخ {expiry_date}. يسعدنا انضمامك، ولأي دعم أو عروض تواصل معنا على {support_phone}."
        ),
        0,
    ),
    (
        "subscription_expiring_soon",
        "expiring_soon",
        "قرب انتهاء الاشتراك",
        (
            "مرحباً {salon_name}، نود تنبيهك أن اشتراك فرع {branch_name} سينتهي بتاريخ {expiry_date}. "
            "تواصل معنا على {support_phone} للحصول على أفضل عروض التجديد."
        ),
        3,
    ),
    (
        "subscription_expired",
        "expired",
        "انتهاء الاشتراك",
        (
            "مرحباً {salon_name}، انتهى اشتراك فرع {branch_name} بتاريخ {expiry_date}. "
            "لتجديد الاشتراك أو معرفة أحدث العروض، يرجى التواصل مع الدعم على {support_phone}."
        ),
        0,
    ),
]


def seed_templates(apps, schema_editor):
    template_model = apps.get_model("subscriptions", "SRBWhatsAppTemplate")
    for slug, notification_type, name, body, days_before in DEFAULT_TEMPLATES:
        template_model.objects.get_or_create(
            name=name,
            notification_type=notification_type,
            defaults={
                "body": body,
                "days_before": days_before,
                "auto_send": True,
                "is_active": True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0004_auto_20260429_2232"),
    ]

    operations = [
        migrations.AlterField(
            model_name="srbwhatsappnotificationlog",
            name="notification_type",
            field=models.CharField(
                choices=[
                    ("new_subscription", "New subscription"),
                    ("expired", "Expired subscription"),
                    ("expiring_soon", "Expiring soon"),
                    ("manual", "Manual message"),
                ],
                max_length=30,
            ),
        ),
        migrations.CreateModel(
            name="SRBWhatsAppTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                (
                    "notification_type",
                    models.CharField(
                        choices=[
                            ("new_subscription", "New subscription"),
                            ("expired", "Expired subscription"),
                            ("expiring_soon", "Expiring soon"),
                            ("manual", "Manual message"),
                        ],
                        max_length=30,
                    ),
                ),
                ("body", models.TextField()),
                ("days_before", models.PositiveIntegerField(default=3)),
                ("auto_send", models.BooleanField(default=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["notification_type", "name"],
            },
        ),
    ]
