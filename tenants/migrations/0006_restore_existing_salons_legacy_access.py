from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0005_alter_salon_phone_length"),
    ]

    # Existing salons keep NULL plan fields and are treated as legacy accounts
    # by application code. No production rows are updated during deployment.
    operations = []
