from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from bookings.models import Bookings, EmployeeSchedules
from main.models import Employee, Customer


class Command(BaseCommand):
    help = (
        "Migrate Bookings rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "Skip rows where tenant cannot be determined or FK targets do not exist."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all Bookings rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching Bookings rows from legacy..."))

        legacy.execute("""
            SELECT id, branch_id, customer_id, appointment_date,
                   schedule_start, schedule_end, employee_id,
                   emp_block_id, duration, status, custom_name,
                   created_at, updated_at
            FROM bookings_bookings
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
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert rows into correct tenant schema
        # ----------------------------------------------------
        for (
            row_id,
            branch_id,
            customer_id,
            appointment_date,
            schedule_start,
            schedule_end,
            employee_id,
            emp_block_id,
            duration,
            status,
            custom_name,
            created_at,
            updated_at,
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping Bookings {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)
            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping Bookings {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # FK CHECK: employee must exist
                if employee_id and not Employee.objects.filter(id=employee_id).exists():
                    self.stdout.write(self.style.ERROR(
                        f"Skipping Bookings {row_id}: employee {employee_id} does not exist in tenant {schema}"
                    ))
                    continue

                # FK CHECK: customer must exist
                if customer_id and not Customer.objects.filter(id=customer_id).exists():
                    self.stdout.write(self.style.ERROR(
                        f"Skipping Bookings {row_id}: customer {customer_id} does not exist in tenant {schema}"
                    ))
                    continue

                # FK CHECK: emp_block must exist (if provided)
                if emp_block_id and not EmployeeSchedules.objects.filter(id=emp_block_id).exists():
                    self.stdout.write(self.style.ERROR(
                        f"Skipping Bookings {row_id}: emp_block {emp_block_id} does not exist in tenant {schema}"
                    ))
                    continue

                # Skip if exists
                if Bookings.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Bookings exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                Bookings.objects.create(
                    id=row_id,
                    branch_id=branch_id,               # raw FK
                    customer_id=customer_id,           # raw FK
                    appointment_date=appointment_date,
                    schedule_start=schedule_start,
                    schedule_end=schedule_end,
                    employee_id=employee_id,           # raw FK
                    emp_block_id=emp_block_id,         # raw FK
                    duration=duration,
                    status=status,
                    custom_name=custom_name,
                    created_at=created_at,
                    updated_at=updated_at,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Bookings created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Bookings migration completed successfully."))
