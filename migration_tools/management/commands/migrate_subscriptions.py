from django.core.management.base import BaseCommand
from django.db import connections

from tenants.models import Salon
from members.models import CustomUser, Package
from subscriptions.models import Subscription


class Command(BaseCommand):
    help = "Migrate Subscription rows from legacy MySQL into PUBLIC schema (using legacy salon_id)."

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()

        self.stdout.write(self.style.MIGRATE_HEADING("Fetching Subscription rows from legacy..."))

        legacy.execute("""
            SELECT 
                id,
                branch_id,
                salon_id,
                date_from,
                date_to,
                price,
                tax,
                total,
                paid,
                support_id,
                package_id,
                created_at
            FROM subscriptions_subscription
        """)

        rows = legacy.fetchall()

        self.stdout.write(self.style.MIGRATE_HEADING("Inserting into PUBLIC schema..."))

        for (
            row_id,
            branch_id,
            salon_id,
            date_from,
            date_to,
            price,
            tax,
            total,
            paid,
            support_id,
            package_id,
            created_at,
        ) in rows:

            # Skip if already exists
            if Subscription.objects.filter(id=row_id).exists():
                self.stdout.write(self.style.WARNING(
                    f"Subscription exists (ID: {row_id}) in PUBLIC"
                ))
                continue

            # Resolve salon (public schema)
            salon = Salon.objects.filter(id=salon_id).first() if salon_id else None

            # Resolve support user
            support = CustomUser.objects.filter(id=support_id).first() if support_id else None

            # Resolve package
            package = Package.objects.filter(id=package_id).first() if package_id else None

            # Insert into PUBLIC schema
            Subscription.objects.create(
                id=row_id,
                salon=salon,
                branch_id=branch_id,
                date_from=date_from,
                date_to=date_to,
                price=price,
                tax=tax,
                total=total,
                paid=paid,
                support=support,
                package=package,
                created_at=created_at,
            )

            self.stdout.write(self.style.SUCCESS(
                f"Subscription created (ID: {row_id}) in PUBLIC (salon_id={salon_id})"
            ))

        self.stdout.write(self.style.SUCCESS("Subscription migration completed successfully."))
