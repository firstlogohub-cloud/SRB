from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import CommissionArchive


class Command(BaseCommand):
    help = "Migrate CommissionArchive records from legacy MySQL into the correct tenant schema using branch.salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch commission archive rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching commission archives from legacy..."))

        legacy.execute("""
            SELECT id, employee_id, commission_amount, paid_amount, remaining,
                   date, order_id, branch_id, shift_id, commission_id
            FROM main_commissionarchive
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
        for (
            archive_id, employee_id, commission_amount, paid_amount,
            remaining, date, order_id, branch_id, shift_id, commission_id
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CommissionArchive {archive_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CommissionArchive {archive_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if CommissionArchive.objects.filter(id=archive_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"CommissionArchive exists (ID: {archive_id}) in {schema}"
                    ))
                    continue

                # Create archive row (preserve ID)
                CommissionArchive.objects.create(
                    id=archive_id,
                    employee_id=employee_id,         # raw FK
                    commission_amount=commission_amount,
                    paid_amount=paid_amount,
                    remaining=remaining,
                    date=date,
                    order_id=order_id,               # raw FK
                    branch_id=branch_id,             # raw FK
                    shift_id=shift_id,               # raw FK
                    commission_id=commission_id,     # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"CommissionArchive created (ID: {archive_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("CommissionArchive migration completed successfully."))
