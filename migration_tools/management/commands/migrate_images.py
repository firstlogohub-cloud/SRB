from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Image


class Command(BaseCommand):
    help = "Migrate Image records from legacy MySQL into tenant schemas only (preserve IDs, ignore public schema)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch images from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching images from legacy..."))

        legacy.execute("""
            SELECT id, image
            FROM main_image
        """)
        images = legacy.fetchall()

        # ----------------------------------------------------
        # Insert images into each tenant schema (ignore public)
        # ----------------------------------------------------
        for tenant in TenantModel.objects.all():

            # Skip public schema explicitly
            if tenant.schema_name == "public":
                continue

            schema = tenant.schema_name
            self.stdout.write(self.style.MIGRATE_HEADING(f"Migrating images into tenant: {schema}"))

            with schema_context(schema):

                for img_id, image_path in images:

                    # Skip if exists
                    if Image.objects.filter(id=img_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Image exists (ID: {img_id}) in {schema}"
                        ))
                        continue

                    # Create image record (preserve ID)
                    Image.objects.create(
                        id=img_id,
                        image=image_path,  # store same file path string
                    )

                    self.stdout.write(self.style.SUCCESS(
                        f"Image created (ID: {img_id}) in {schema}"
                    ))

        self.stdout.write(self.style.SUCCESS("Image migration completed successfully."))
