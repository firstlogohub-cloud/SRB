from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from bookings.models import BookingShifts


class Command(BaseCommand):
    help = (
        "Migrate BookingShifts rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "Skip rows where tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all BookingShifts rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching BookingShifts rows from legacy..."))

        legacy.execute("""
            SELECT id, week_day, shift_start, shift_end, branch_id
            FROM bookings_bookingshifts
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
            row_id,
            week_day,
            shift_start,
            shift_end,
            branch_id,
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BookingShifts {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BookingShifts {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if BookingShifts.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"BookingShifts exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                BookingShifts.objects.create(
                    id=row_id,
                    week_day=week_day,
                    shift_start=shift_start,
                    shift_end=shift_end,
                    branch_id=branch_id,   # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"BookingShifts created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("BookingShifts migration completed successfully."))
