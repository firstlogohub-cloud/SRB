from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Commission


class Command(BaseCommand):
    help = "Fix Commission.date in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original commission date values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch commissions from legacy DB
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, date, branch_id
            FROM main_commission
        """)
        legacy_commissions = legacy.fetchall()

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
        # Update existing commissions in each tenant schema
        # ----------------------------------------------------
        for commission_id, date_value, branch_id in legacy_commissions:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Commission {commission_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Commission {commission_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if commission exists in tenant DB
                try:
                    commission = Commission.objects.get(id=commission_id)
                except Commission.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] Commission {commission_id} missing — skipping"
                    ))
                    continue

                # Update only date
                Commission.objects.filter(id=commission_id).update(date=date_value)
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Commission {commission_id} date → {date_value}"
                ))

        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
