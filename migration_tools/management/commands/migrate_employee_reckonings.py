from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import EmployeeReckoning


class Command(BaseCommand):
    help = (
        "Migrate EmployeeReckoning rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "Skip rows where tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all EmployeeReckoning rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching EmployeeReckoning rows from legacy..."))

        legacy.execute("""
            SELECT id, employee_id, user_id, total_creditor, total_debitor,
                   final_credit, branch_id, date_created
            FROM main_employeereckoning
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
            row_id,
            employee_id,
            user_id,
            total_creditor,
            total_debitor,
            final_credit,
            branch_id,
            date_created,
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping EmployeeReckoning {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping EmployeeReckoning {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if EmployeeReckoning.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"EmployeeReckoning exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                EmployeeReckoning.objects.create(
                    id=row_id,
                    employee_id=employee_id,       # raw FK
                    user_id=user_id,
                    total_creditor=total_creditor,
                    total_debitor=total_debitor,
                    final_credit=final_credit,
                    branch_id=branch_id,           # raw FK
                    date_created=date_created,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"EmployeeReckoning created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("EmployeeReckoning migration completed successfully."))
