from django.core.management.base import BaseCommand
from django_tenants.utils import tenant_context

from main.models import Branch
from tenants.models import Salon
from whatsapp_app.crm import (
    create_inactive_customers_notification,
    inactive_customers_count,
)


class Command(BaseCommand):
    help = "Create daily CRM notifications for customers with no paid completed visit in the selected period."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30, help="Inactive period in days.")
        parser.add_argument("--schema", default="", help="Run for one tenant schema only.")
        parser.add_argument("--dry-run", action="store_true", help="Show counts without creating notifications.")

    def handle(self, *args, **options):
        days = options["days"]
        schema = options["schema"]
        dry_run = options["dry_run"]

        salons = Salon.objects.all().order_by("schema_name")
        if schema:
            salons = salons.filter(schema_name=schema)

        created = 0
        checked_branches = 0

        for salon in salons:
            with tenant_context(salon):
                branches = Branch.objects.filter(status=True).order_by("id")
                for branch in branches:
                    checked_branches += 1
                    count = inactive_customers_count(branch.id, days=days)
                    if dry_run:
                        self.stdout.write(
                            "%s / branch %s: %s inactive customer(s)"
                            % (salon.schema_name, branch.id, count)
                        )
                        continue

                    notification, was_created = create_inactive_customers_notification(
                        branch,
                        count,
                        days=days,
                        tenant=salon,
                    )
                    if was_created:
                        created += 1

        if dry_run:
            self.stdout.write(self.style.SUCCESS("Checked %s branch(es)." % checked_branches))
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "Created %s inactive CRM notification(s) after checking %s branch(es)."
                    % (created, checked_branches)
                )
            )
