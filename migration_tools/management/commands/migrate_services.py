from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Service


class Command(BaseCommand):
    help = "Migrate Service records from legacy MySQL into the correct tenant schema using branch.salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch services from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching services from legacy..."))

        legacy.execute("""
            SELECT id, name, image_id, price, branch_id, duration
            FROM main_service
        """)
        services = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch branch → salon mapping from legacy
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
        # Insert services into correct tenant schema
        # ----------------------------------------------------
        for (
            service_id, name, image_id, price,
            branch_id, duration
        ) in services:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping service {service_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping service {service_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if Service.objects.filter(id=service_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Service exists (ID: {service_id}) in {schema}"
                    ))
                    continue

                # Create service (preserve ID)
                Service.objects.create(
                    id=service_id,
                    name=name,
                    image_id=image_id,  # raw FK to Image
                    price=price,
                    branch_id=branch_id,  # raw FK to Branch
                    duration=duration,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Service created (ID: {service_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Service migration completed successfully."))
