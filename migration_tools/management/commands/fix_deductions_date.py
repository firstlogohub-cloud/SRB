from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Deduction


class Command(BaseCommand):
    help = "Fix Deduction.date in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original deduction date values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch deductions from legacy DB
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, date, branch_id
            FROM main_deduction
        """)
        legacy_rows = legacy.fetchall()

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

        updated_count = 0
        skipped_count = 0

        # ----------------------------------------------------
        # Update existing deductions in each tenant schema
        # ----------------------------------------------------
        for deduction_id, date_value, branch_id in legacy_rows:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Deduction {deduction_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Deduction {deduction_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if deduction exists in tenant DB
                try:
                    deduction = Deduction.objects.get(id=deduction_id)
                except Deduction.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] Deduction {deduction_id} missing — skipping"
                    ))
                    continue

                # Update only date
                Deduction.objects.filter(id=deduction_id).update(date=date_value)
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Deduction {deduction_id} date → {date_value}"
                ))

        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
