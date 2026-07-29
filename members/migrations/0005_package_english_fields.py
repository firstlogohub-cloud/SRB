from django.db import migrations, models


def seed_package_english_content(apps, schema_editor):
    Package = apps.get_model("members", "Package")
    defaults = {
        "basic": {
            "name_en": "Basic Package",
            "badge_text_en": "Basic Package",
            "short_description_en": "Core salon, branch, sales, and invoice management.",
            "features_en": "\n".join([
                "Salon and branch profile management",
                "Core sales and invoices",
                "Employee and schedule management",
                "Customer management",
                "Point of sale and invoices",
                "Financial and administrative reports",
                "Support throughout the week",
                "Free monthly updates",
            ]),
            "cta_label_en": "Subscribe",
        },
        "premium": {
            "name_en": "Premium Package",
            "badge_text_en": "Premium Package",
            "short_description_en": "Full operations with booking, WhatsApp CRM, and customer management.",
            "features_en": "\n".join([
                "Everything in Basic",
                "Complete booking system",
                "WhatsApp CRM and customer communication",
                "Accounting, POS, and invoices",
                "Customer and inventory management",
                "Electronic payment acceptance",
                "Customer review system",
                "300 SMS messages monthly",
                "Support, training, and monthly updates",
            ]),
            "cta_label_en": "Subscribe",
        },
    }

    for package in Package.objects.all():
        key = package.plan_code or package.access_level
        values = defaults.get(key)
        if not values and "سنوي" in (package.name or ""):
            values = {
                "name_en": "Annual Subscription",
                "badge_text_en": "Annual Subscription",
                "short_description_en": "A yearly SRB subscription package.",
                "features_en": "",
                "cta_label_en": "Subscribe",
            }
        if not values:
            continue
        changed_fields = []
        for field, value in values.items():
            if not getattr(package, field):
                setattr(package, field, value)
                changed_fields.append(field)
        if changed_fields:
            package.save(update_fields=changed_fields)


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0004_normalize_picker_packages"),
    ]

    operations = [
        migrations.AddField(
            model_name="package",
            name="name_en",
            field=models.CharField(blank=True, null=True, max_length=80),
        ),
        migrations.AddField(
            model_name="package",
            name="short_description_en",
            field=models.CharField(blank=True, null=True, max_length=220),
        ),
        migrations.AddField(
            model_name="package",
            name="badge_text_en",
            field=models.CharField(blank=True, null=True, max_length=80),
        ),
        migrations.AddField(
            model_name="package",
            name="features_en",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="package",
            name="cta_label_en",
            field=models.CharField(blank=True, null=True, max_length=60),
        ),
    ]
