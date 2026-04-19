from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from bookings.models import BookingService, Bookings
from main.models import Service


class Command(BaseCommand):
    help = (
        "Migrate BookingService rows from legacy MySQL into the correct tenant schema. "
        "Routing: booking → branch → salon → tenant. "
        "Skip rows where tenant cannot be determined or FK targets do not exist."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all BookingService rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching BookingService rows from legacy..."))

        legacy.execute("""
            SELECT id, service_id, booking_id
            FROM booking_booking_services
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch booking → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching booking → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM bookings_bookings
        """)
        booking_branch_map = {booking_id: branch_id for booking_id, branch_id in legacy.fetchall()}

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
        # Build mapping: salon_id → tenant schema (exclude public)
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
            service_id,
            booking_id,
        ) in rows:

            # Determine branch from booking
            branch_id = booking_branch_map.get(booking_id)
            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BookingService {row_id}: booking {booking_id} has no branch"
                ))
                continue

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BookingService {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)
            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BookingService {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # FK CHECK: booking must exist
                if not Bookings.objects.filter(id=booking_id).exists():
                    self.stdout.write(self.style.ERROR(
                        f"Skipping BookingService {row_id}: booking {booking_id} does not exist in tenant {schema}"
                    ))
                    continue

                # FK CHECK: service must exist
                if service_id and not Service.objects.filter(id=service_id).exists():
                    self.stdout.write(self.style.ERROR(
                        f"Skipping BookingService {row_id}: service {service_id} does not exist in tenant {schema}"
                    ))
                    continue

                # Skip if exists
                if BookingService.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"BookingService exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                BookingService.objects.create(
                    id=row_id,
                    service_id=service_id,     # raw FK
                    booking_id=booking_id,     # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"BookingService created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("BookingService migration completed successfully."))
