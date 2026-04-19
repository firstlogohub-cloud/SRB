from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import ReckoningDetail, Reckoning, Employee, Commission


class Command(BaseCommand):
    help = (
        "Migrate ReckoningDetail rows from legacy MySQL into the correct tenant schema. "
        "Routing: employee → branch → salon → tenant. "
        "Skip rows where tenant or required FK does not exist."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch employee → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching employee → branch mapping from legacy..."))
        legacy.execute("""
            SELECT id, branch_id
            FROM main_employee
        """)
        employee_branch_map = {emp_id: branch_id for emp_id, branch_id in legacy.fetchall()}

        # ----------------------------------------------------
        # Fetch branch → salon mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching branch → salon mapping from legacy..."))
        legacy.execute("""
            SELECT id, salon_id
            FROM main_branch
        """)
        branch_salon_map = {branch_id: salon_id for branch_id, salon_id in legacy.fetchall()}

        # ----------------------------------------------------
        # Map salon → tenant schema
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Building salon → tenant schema mapping..."))
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Fetch ReckoningDetail rows from legacy
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching ReckoningDetail rows from legacy..."))
        legacy.execute("""
            SELECT id, reckoning_id, employee_id, commission_id,
                   remaining_dues, deducted_amount, statement
            FROM main_reckoningdetail
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Insert rows into correct tenant schema
        # ----------------------------------------------------
        for (
            row_id, reckoning_id, employee_id, commission_id,
            remaining_dues, deducted_amount, statement
        ) in rows:

            # Determine employee → branch
            branch_id = employee_branch_map.get(employee_id)
            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ReckoningDetail {row_id}: employee {employee_id} has no branch in legacy"
                ))
                continue

            # Determine branch → salon
            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ReckoningDetail {row_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)
            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping ReckoningDetail {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if ReckoningDetail.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"ReckoningDetail exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Validate FK: Reckoning
                if reckoning_id and not Reckoning.objects.filter(id=reckoning_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Skipping ReckoningDetail {row_id}: reckoning {reckoning_id} not found in {schema}"
                    ))
                    continue

                # Validate FK: Employee
                if employee_id and not Employee.objects.filter(id=employee_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Skipping ReckoningDetail {row_id}: employee {employee_id} not found in {schema}"
                    ))
                    continue

                # Validate FK: Commission
                if commission_id and not Commission.objects.filter(id=commission_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Skipping ReckoningDetail {row_id}: commission {commission_id} not found in {schema}"
                    ))
                    continue

                # Create row
                ReckoningDetail.objects.create(
                    id=row_id,
                    reckoning_id=reckoning_id,
                    employee_id=employee_id,
                    commission_id=commission_id,
                    remaining_dues=remaining_dues,
                    deducted_amount=deducted_amount,
                    statement=statement,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"ReckoningDetail created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("ReckoningDetail migration completed successfully."))
