from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Employee


class Command(BaseCommand):
    help = "Fix Employee.join_date in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original employee join_date values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch only the fields we need
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, join_date, salon_id
            FROM main_employee
        """)
        legacy_rows = legacy.fetchall()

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
        # Update existing employees in each tenant schema
        # ----------------------------------------------------
        for emp_id, join_date, salon_id in legacy_rows:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.WARNING(
                    f"Skipping Employee {emp_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if employee exists in tenant DB
                try:
                    employee = Employee.objects.get(id=emp_id)
                except Employee.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] Employee {emp_id} missing — skipping"
                    ))
                    continue

                # Update only join_date
                Employee.objects.filter(id=emp_id).update(join_date=join_date)
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Employee {emp_id} join_date → {join_date}"
                ))

        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
