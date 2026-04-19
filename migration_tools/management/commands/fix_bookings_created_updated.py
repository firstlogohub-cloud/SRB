from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from bookings.models import Bookings


class Command(BaseCommand):
    help = "Fix Bookings.created_at and Bookings.updated_at using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original Bookings created_at / updated_at values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch Bookings from legacy DB
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, created_at, updated_at, branch_id
            FROM bookings_bookings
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
        salon_to_schema = {
            tenant.id: tenant.schema_name
            for tenant in TenantModel.objects.all()
            if tenant.schema_name != "public"
        }

        updated_count = 0
        skipped_count = 0

        # ----------------------------------------------------
        # Update existing Bookings rows in each tenant schema
        # ----------------------------------------------------
        for booking_id, created_at, updated_at, branch_id in legacy_rows:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Bookings {booking_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Bookings {booking_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if booking exists in tenant DB
                try:
                    Bookings.objects.get(id=booking_id)
                except Bookings.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] Bookings {booking_id} missing — skipping"
                    ))
                    continue

                # Update only created_at and updated_at
                Bookings.objects.filter(id=booking_id).update(
                    created_at=created_at,
                    updated_at=updated_at,
                )
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Bookings {booking_id} → created_at={created_at}, updated_at={updated_at}"
                ))

        # ----------------------------------------------------
        # Summary
        # ----------------------------------------------------
        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
