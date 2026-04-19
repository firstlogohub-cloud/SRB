from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import EmployeeReckoning


class Command(BaseCommand):
    help = "Fix EmployeeReckoning.date_created in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original EmployeeReckoning date_created values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch EmployeeReckoning from legacy DB
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, date_created, branch_id
            FROM main_employeereckoning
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
        # Update existing EmployeeReckoning rows in each tenant schema
        # ----------------------------------------------------
        for rec_id, date_value, branch_id in legacy_rows:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping EmployeeReckoning {rec_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping EmployeeReckoning {rec_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if EmployeeReckoning exists in tenant DB
                try:
                    EmployeeReckoning.objects.get(id=rec_id)
                except EmployeeReckoning.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] EmployeeReckoning {rec_id} missing — skipping"
                    ))
                    continue

                # Update only date_created
                EmployeeReckoning.objects.filter(id=rec_id).update(date_created=date_value)
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated EmployeeReckoning {rec_id} date_created → {date_value}"
                ))

        # ----------------------------------------------------
        # Summary
        # ----------------------------------------------------
        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
