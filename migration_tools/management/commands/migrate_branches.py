from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context
from tenants.models import Salon
from main.models import Branch  # tenant app
from django.utils.text import slugify

class Command(BaseCommand):
    help = "Migrate branches into tenant schemas safely"

    def handle(self, *args, **kwargs):
        # 1️⃣ Fetch branches from legacy MySQL
        cursor = connections['legacy'].cursor()
        cursor.execute("""
            SELECT
                id,
                name,
                salon_id,
                location,
                gender_type,
                banner,
                description,
                slug,
                booking_status,
                lat,
                longt,
                date_from,
                date_to,
                status
            FROM main_branch
        """)
        branches = cursor.fetchall()

        self.stdout.write(self.style.SUCCESS(f"Found {len(branches)} branches in legacy DB"))

        for (
            branch_id,
            name,
            salon_id,
            location,
            gender_type,
            banner,
            description,
            slug,
            booking_status,
            lat,
            longt,
            date_from,
            date_to,
            status,
        ) in branches:

            try:
                # Get the salon in public schema
                salon = Salon.objects.get(id=salon_id)
            except Salon.DoesNotExist:
                self.stdout.write(self.style.WARNING(
                    f"Skipping branch '{name}': salon {salon_id} not found"
                ))
                continue

            schema_name = salon.schema_name

            if schema_name != "public":
            # ✅ Switch to tenant schema
                with schema_context(schema_name):
                    # Skip if branch already exists
                    if Branch.objects.filter(id=branch_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Branch '{name}' already exists in schema {schema_name}"
                        ))
                        continue

                    # Create the branch
                    Branch.objects.create(
                        id=branch_id,  # preserve original ID
                        name=name,
                        salon=salon,
                        location=location,
                        gender_type=gender_type,
                        banner=banner,
                        description=description,
                        slug=slug or slugify(name),
                        booking_status=bool(booking_status),
                        lat=lat,
                        longt=longt,
                        date_from=date_from,
                        date_to=date_to,
                        status=bool(status),
                    )

                    self.stdout.write(self.style.SUCCESS(
                        f"Migrated branch '{name}' → schema {schema_name}"
                    ))
