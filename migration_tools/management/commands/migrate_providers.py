from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Provider


class Command(BaseCommand):
    help = "Migrate Provider records from legacy MySQL into the correct tenant schema using salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch providers from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching providers from legacy..."))

        legacy.execute("""
            SELECT id, name, phone, tax_number, salon_id
            FROM main_provider
        """)
        providers = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert providers into correct tenant schema
        # ----------------------------------------------------
        for provider_id, name, phone, tax_number, salon_id in providers:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping provider {provider_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if Provider.objects.filter(id=provider_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Provider exists (ID: {provider_id}) in {schema}"
                    ))
                    continue

                # Create provider (preserve ID)
                Provider.objects.create(
                    id=provider_id,
                    name=name,
                    phone=phone,
                    tax_number=tax_number,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Provider created (ID: {provider_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Provider migration completed successfully."))
