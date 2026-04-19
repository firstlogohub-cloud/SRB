from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Shift


class Command(BaseCommand):
    help = "Fix Shift.created_at and Shift.updated_at in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original shift created_at / updated_at values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch shifts from legacy DB
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, branch_id, created_at, updated_at
            FROM main_shift
        """)
        legacy_shifts = legacy.fetchall()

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
        # Update existing shifts in each tenant schema
        # ----------------------------------------------------
        for shift_id, branch_id, created_at, updated_at in legacy_shifts:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Shift {shift_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Shift {shift_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if shift exists in tenant DB
                try:
                    shift = Shift.objects.get(id=shift_id)
                except Shift.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] Shift {shift_id} missing — skipping"
                    ))
                    continue

                # Update only created_at and updated_at
                Shift.objects.filter(id=shift_id).update(
                    created_at=created_at,
                    updated_at=updated_at,
                )
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Shift {shift_id} → created_at={created_at}, updated_at={updated_at}"
                ))

        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
