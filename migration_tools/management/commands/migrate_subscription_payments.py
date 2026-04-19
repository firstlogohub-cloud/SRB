from django.core.management.base import BaseCommand
from django.db import connections

from members.models import CustomUser
from subscriptions.models import Subscription, Payments


class Command(BaseCommand):
    help = "Migrate Payments rows from legacy MySQL into PUBLIC schema."

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()

        self.stdout.write(self.style.MIGRATE_HEADING("Fetching Payments rows from legacy..."))

        legacy.execute("""
            SELECT 
                id,
                subscription_id,
                amount,
                branch_id,
                support_id,
                created_at
            FROM subscriptions_payments
        """)

        rows = legacy.fetchall()

        self.stdout.write(self.style.MIGRATE_HEADING("Inserting into PUBLIC schema..."))

        for (
            row_id,
            subscription_id,
            amount,
            branch_id,
            support_id,
            created_at,
        ) in rows:

            # Skip if already exists in PUBLIC
            if Payments.objects.filter(id=row_id).exists():
                self.stdout.write(self.style.WARNING(
                    f"Payment exists (ID: {row_id}) in PUBLIC"
                ))
                continue

            # Resolve subscription (public schema)
            subscription = Subscription.objects.filter(id=subscription_id).first() if subscription_id else None

            # Resolve support user (public schema)
            support = CustomUser.objects.filter(id=support_id).first() if support_id else None

            # Create payment in PUBLIC schema
            Payments.objects.create(
                id=row_id,
                subscription=subscription,
                amount=amount,
                branch_id=branch_id,   # integer only
                support=support,
                created_at=created_at,
            )

            self.stdout.write(self.style.SUCCESS(
                f"Payment created (ID: {row_id}) in PUBLIC"
            ))

        self.stdout.write(self.style.SUCCESS("Payments migration completed successfully."))
