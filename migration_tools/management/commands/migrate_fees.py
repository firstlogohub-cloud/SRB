from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Fee


class Command(BaseCommand):
    help = "Migrate Fee records from legacy MySQL into the correct tenant schema using branch.salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch fees from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching fees from legacy..."))

        legacy.execute("""
            SELECT id, name, branch_id
            FROM main_fee
        """)
        rows = legacy.fetchall()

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
        for (fee_id, name, branch_id) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping Fee {fee_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping Fee {fee_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if Fee.objects.filter(id=fee_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Fee exists (ID: {fee_id}) in {schema}"
                    ))
                    continue

                # Create fee (preserve ID)
                Fee.objects.create(
                    id=fee_id,
                    name=name,
                    branch_id=branch_id,   # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Fee created (ID: {fee_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Fee migration completed successfully."))
