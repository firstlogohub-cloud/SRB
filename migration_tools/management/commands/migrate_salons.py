from django.core.management.base import BaseCommand
from django.db import connections
from tenants.models import Salon
from clients.models import Domain
from django.contrib.auth import get_user_model
from django_tenants.utils import schema_exists

User = get_user_model()

class Command(BaseCommand):
    help = "Migrate salons, create schemas, and domains (preserve IDs and owner)"

    def handle(self, *args, **kwargs):
        cursor = connections['legacy'].cursor()
        cursor.execute("""
            SELECT
                id,
                name,
                tax_status,
                tax_number,
                phone,
                demo
            FROM main_salon
        """)
        salons = cursor.fetchall()

        for (
            salon_id,
            name,
            tax_status,
            tax_number,
            phone,
            demo,
        ) in salons:

            schema_name = f"salon{salon_id}"

            if Salon.objects.filter(id=salon_id).exists():
                self.stdout.write(self.style.WARNING(f"Salon already exists: {name}"))
                continue

            # Get the owner user (can be None)
            # owner = User.objects.filter(id=owner).first()

            # Create the Salon in shared/public schema
            salon = Salon.objects.create(
                id=salon_id,               # preserve original ID
                schema_name=schema_name,
                name=name,
                # owner=owner,
                tax_status=bool(tax_status),
                tax_number=tax_number,
                phone=phone,
                demo=bool(demo),
            )

            # Create domain for local development
            Domain.objects.create(
                domain=f"{schema_name}.localhost",
                tenant=salon,
                is_primary=True,
            )

            # Auto-create tenant schema if it doesn't exist
            if not schema_exists(schema_name):
                salon.create_schema(check_if_exists=True)

            self.stdout.write(
                self.style.SUCCESS(f"Salon created: {name} (ID: {salon_id}, schema: {schema_name})")
            )
