from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import ServiceExpense


class Command(BaseCommand):
    help = (
        "Migrate ServiceExpense rows from legacy MySQL into the correct tenant schema. "
        "Routing: service_item → branch → salon → tenant. "
        "Skip rows where service_item is NULL or tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections['legacy'].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all service expenses from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching service expenses from legacy..."))

        legacy.execute("""
            SELECT id, date, service_item_id, cost
            FROM main_serviceexpense
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch service_item → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching service_item → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_serviceitem
        """)
        item_branch_map = {item_id: branch_id for item_id, branch_id in legacy.fetchall()}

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
        # Insert rows into correct tenant schema
        # ----------------------------------------------------
        for (row_id, date, service_item_id, cost) in rows:

            # service_item is required to determine tenant
            if not service_item_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceExpense {row_id}: service_item is NULL"
                ))
                continue

            # Determine branch from service_item
            branch_id = item_branch_map.get(service_item_id)

            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceExpense {row_id}: service_item {service_item_id} has no branch_id"
                ))
                continue

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceExpense {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ServiceExpense {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if ServiceExpense.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"ServiceExpense exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                ServiceExpense.objects.create(
                    id=row_id,
                    date=date,
                    service_item_id=service_item_id,   # raw FK
                    cost=cost,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"ServiceExpense created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("ServiceExpense migration completed successfully."))
