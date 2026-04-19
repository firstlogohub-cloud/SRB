from django.core.management.base import BaseCommand
from django.db import connections
from members.models import Package


class Command(BaseCommand):
    help = (
        "Migrate Package rows from legacy MySQL into the public schema. "
        "This model is shared and not tenant-specific."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()

        # ----------------------------------------------------
        # Fetch all Package rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching Package rows from legacy..."))

        legacy.execute("""
            SELECT id, name, days, price
            FROM subscriptions_package
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Insert rows directly into public schema
        # ----------------------------------------------------
        for (
            row_id,
            name,
            days,
            price,
        ) in rows:

            # Skip if exists
            if Package.objects.filter(id=row_id).exists():
                self.stdout.write(self.style.WARNING(
                    f"Package exists (ID: {row_id}) in public schema"
                ))
                continue

            # Create row (preserve ID)
            Package.objects.create(
                id=row_id,
                name=name,
                days=days,
                price=price,
            )

            self.stdout.write(self.style.SUCCESS(
                f"Package created (ID: {row_id}) in public schema"
            ))

        self.stdout.write(self.style.SUCCESS("Package migration completed successfully."))
