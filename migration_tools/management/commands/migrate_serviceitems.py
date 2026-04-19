from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import ServiceItem


class Command(BaseCommand):
    help = "Migrate ServiceItem records from legacy MySQL into the correct tenant schema using branch.salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch service items from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching service items from legacy..."))

        legacy.execute("""
            SELECT id, name, branch_id
            FROM main_serviceitem
        """)
        items = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch branch → salon mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching branch → salon mapping..."))

        legacy.execute("""
            SELECT id, salon_id
            FROM main_branch
        """)
        branch_salon_map = {branch_id: salon_id for branch_id, salon_id in legacy.fetchall()}

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert items into correct tenant schema
        # ----------------------------------------------------
        for (item_id, name, branch_id) in items:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceItem {item_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceItem {item_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if ServiceItem.objects.filter(id=item_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"ServiceItem exists (ID: {item_id}) in {schema}"
                    ))
                    continue

                # Create item (preserve ID)
                ServiceItem.objects.create(
                    id=item_id,
                    name=name,
                    branch_id=branch_id,   # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"ServiceItem created (ID: {item_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("ServiceItem migration completed successfully."))
