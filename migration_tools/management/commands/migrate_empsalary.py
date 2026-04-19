from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import EmpSalary


class Command(BaseCommand):
    help = (
        "Migrate EmpSalary rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "Skip rows where tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all EmpSalary rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching EmpSalary rows from legacy..."))

        legacy.execute("""
            SELECT id, employee_id, amount, branch_id, date, status
            FROM main_empsalary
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
            amount,
            branch_id,
            date,
            status,
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping EmpSalary {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping EmpSalary {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if EmpSalary.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"EmpSalary exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                EmpSalary.objects.create(
                    id=row_id,
                    employee_id=employee_id,   # raw FK
                    amount=amount,
                    branch_id=branch_id,       # raw FK
                    date=date,
                    status=status,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"EmpSalary created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("EmpSalary migration completed successfully."))
