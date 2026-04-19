from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import DaysReport


class Command(BaseCommand):
    help = (
        "Migrate DaysReport rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "Skip rows where tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all days report rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching days reports from legacy..."))

        legacy.execute("""
            SELECT id, shift_start_at, shift_end_at, total_invoices,
                   total_income, total_commissions, total_purchases,
                   total_incidental_purchases, branch_id
            FROM main_daysreport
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
            row_id, shift_start_at, shift_end_at, total_invoices,
            total_income, total_commissions, total_purchases,
            total_incidental_purchases, branch_id
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping DaysReport {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping DaysReport {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if DaysReport.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"DaysReport exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                DaysReport.objects.create(
                    id=row_id,
                    shift_start_at=shift_start_at,
                    shift_end_at=shift_end_at,
                    total_invoices=total_invoices,
                    total_income=total_income,
                    total_commissions=total_commissions,
                    total_purchases=total_purchases,
                    total_incidental_purchases=total_incidental_purchases,
                    branch_id=branch_id,   # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"DaysReport created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("DaysReport migration completed successfully."))
