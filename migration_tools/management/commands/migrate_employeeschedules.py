from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from bookings.models import EmployeeSchedules
from main.models import Employee


class Command(BaseCommand):
    help = (
        "Migrate EmployeeSchedules rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "Skip rows where tenant cannot be determined or employee does not exist."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all EmployeeSchedules rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching EmployeeSchedules rows from legacy..."))

        legacy.execute("""
            SELECT id, employee_id, branch_id,
                   schedule_start, schedule_end,
                   shift_start, shift_end,
                   appointment_date, block_at,
                   is_admin, created_at, updated_at
            FROM bookings_employeeschedules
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
        # Build mapping: salon_id → tenant schema (exclude public)
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":   # exclude public schema
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert rows into correct tenant schema
        # ----------------------------------------------------
        for (
            row_id,
            employee_id,
            branch_id,
            schedule_start,
            schedule_end,
            shift_start,
            shift_end,
            appointment_date,
            block_at,
            is_admin,
            created_at,
            updated_at,
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping EmployeeSchedules {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)
            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping EmployeeSchedules {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # NEW RULE: employee must exist inside tenant schema
                if employee_id and not Employee.objects.filter(id=employee_id).exists():
                    self.stdout.write(self.style.ERROR(
                        f"Skipping EmployeeSchedules {row_id}: employee {employee_id} does not exist in tenant {schema}"
                    ))
                    continue

                # Skip if exists
                if EmployeeSchedules.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"EmployeeSchedules exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                EmployeeSchedules.objects.create(
                    id=row_id,
                    employee_id=employee_id,       # raw FK
                    branch_id=branch_id,           # raw FK
                    schedule_start=schedule_start,
                    schedule_end=schedule_end,
                    shift_start=shift_start,
                    shift_end=shift_end,
                    appointment_date=appointment_date,
                    block_at=block_at,
                    is_admin=is_admin,
                    created_at=created_at,
                    updated_at=updated_at,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"EmployeeSchedules created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("EmployeeSchedules migration completed successfully."))
