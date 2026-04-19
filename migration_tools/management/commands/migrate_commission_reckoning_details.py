from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import CommissionReckoningDetail


class Command(BaseCommand):
    help = (
        "Migrate CommissionReckoningDetail rows from legacy MySQL into the correct tenant schema. "
        "Routing: commission_reckoning → branch → salon → tenant. "
        "Skip rows where tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all CommissionReckoningDetail rows
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching CommissionReckoningDetail rows from legacy..."))

        legacy.execute("""
            SELECT id, commission_reckoning_id, employee_id, commission_id,
                   remaining_dues, paid_amount
            FROM main_commissionreckoningdetail
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch commission_reckoning → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching CommissionReckoning → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_commissionreckoning
        """)
        reckoning_branch_map = {reck_id: branch_id for reck_id, branch_id in legacy.fetchall()}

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
            commission_reckoning_id,
            employee_id,
            commission_id,
            remaining_dues,
            paid_amount,
        ) in rows:

            # Determine branch from commission_reckoning
            branch_id = reckoning_branch_map.get(commission_reckoning_id)

            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CommissionReckoningDetail {row_id}: "
                    f"commission_reckoning {commission_reckoning_id} has no branch"
                ))
                continue

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CommissionReckoningDetail {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CommissionReckoningDetail {row_id}: "
                    f"salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if CommissionReckoningDetail.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"CommissionReckoningDetail exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                CommissionReckoningDetail.objects.create(
                    id=row_id,
                    commission_reckoning_id=commission_reckoning_id,  # raw FK
                    employee_id=employee_id,                          # raw FK
                    commission_id=commission_id,                      # raw FK
                    remaining_dues=remaining_dues,
                    paid_amount=paid_amount,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"CommissionReckoningDetail created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("CommissionReckoningDetail migration completed successfully."))
