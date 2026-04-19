from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import IncidentalProduct


class Command(BaseCommand):
    help = "Migrate IncidentalProduct records from legacy MySQL into the correct tenant schema using salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch incidental products from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching incidental products from legacy..."))

        legacy.execute("""
            SELECT id, name, sale_price, salon_id, branch_id
            FROM main_incidentalproduct
        """)
        products = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert incidental products into correct tenant schema
        # ----------------------------------------------------
        for prod_id, name, sale_price, salon_id, branch_id in products:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping incidental product {prod_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if IncidentalProduct.objects.filter(id=prod_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"IncidentalProduct exists (ID: {prod_id}) in {schema}"
                    ))
                    continue

                # Create incidental product (preserve ID)
                IncidentalProduct.objects.create(
                    id=prod_id,
                    name=name,
                    sale_price=sale_price,
                    branch_id=branch_id,  # raw FK, no validation
                )

                self.stdout.write(self.style.SUCCESS(
                    f"IncidentalProduct created (ID: {prod_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("IncidentalProduct migration completed successfully."))
