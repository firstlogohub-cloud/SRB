from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import FeeExpense


class Command(BaseCommand):
    help = (
        "Migrate FeeExpense rows from legacy MySQL into the correct tenant schema. "
        "Routing: fee → branch → salon → tenant. "
        "Skip rows where fee is NULL or tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections['legacy'].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all fee expenses from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching fee expenses from legacy..."))

        legacy.execute("""
            SELECT id, date, fee_id, cost
            FROM main_feeexpense
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch fee → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching fee → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_fee
        """)
        fee_branch_map = {fee_id: branch_id for fee_id, branch_id in legacy.fetchall()}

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
        for (row_id, date, fee_id, cost) in rows:

            # fee is required to determine tenant
            if not fee_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping FeeExpense {row_id}: fee is NULL"
                ))
                continue

            # Determine branch from fee
            branch_id = fee_branch_map.get(fee_id)

            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping FeeExpense {row_id}: fee {fee_id} has no branch_id"
                ))
                continue

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping FeeExpense {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping FeeExpense {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if FeeExpense.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"FeeExpense exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                FeeExpense.objects.create(
                    id=row_id,
                    date=date,
                    fee_id=fee_id,   # raw FK
                    cost=cost,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"FeeExpense created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("FeeExpense migration completed successfully."))
