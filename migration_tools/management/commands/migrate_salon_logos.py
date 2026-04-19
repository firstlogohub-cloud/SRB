from django.core.management.base import BaseCommand
from django.db import connections
from tenants.models import Salon


class Command(BaseCommand):
    help = "Migrate salon logo column (path only) from legacy DB to new public schema"

    def handle(self, *args, **kwargs):
        cursor = connections['legacy'].cursor()
        cursor.execute("""
            SELECT id, logo
            FROM main_salon
        """)
        rows = cursor.fetchall()

        for salon_id, logo_path in rows:

            try:
                salon = Salon.objects.get(id=salon_id)
            except Salon.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"Salon not found: {salon_id}"))
                continue

            if not logo_path:
                self.stdout.write(self.style.WARNING(f"Salon {salon_id}: No logo"))
                continue

            # Directly assign the path (no file operations)
            salon.logo = logo_path
            salon.save(update_fields=["logo"])

            self.stdout.write(self.style.SUCCESS(
                f"Logo path migrated for salon {salon_id}: {logo_path}"
            ))
