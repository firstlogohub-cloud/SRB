from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import ServiceProvider


class Command(BaseCommand):
    help = (
        "Migrate ServiceProvider rows from legacy MySQL into the correct tenant schema. "
        "Routing: salon → tenant. "
        "Skip rows where tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all ServiceProvider rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching ServiceProvider rows from legacy..."))

        legacy.execute("""
            SELECT id, name, tax_status, tax_number, salon_id
            FROM main_serviceprovider
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Building salon → tenant schema mapping..."))

        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert rows into correct tenant schema
        # ----------------------------------------------------
        for (
            row_id,
            name,
            tax_status,
            tax_number,
            salon_id,
        ) in rows:

            # Determine tenant schema from salon
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceProvider {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if ServiceProvider.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"ServiceProvider exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                ServiceProvider.objects.create(
                    id=row_id,
                    name=name,
                    tax_status=tax_status,
                    tax_number=tax_number,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"ServiceProvider created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("ServiceProvider migration completed successfully."))
