from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import IncidentalPurchase


class Command(BaseCommand):
    help = "Fix IncidentalPurchase.date_created in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original incidental purchase date_created values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch only the fields we need
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, date_created, salon_id
            FROM main_incidentalpurchase
        """)
        legacy_rows = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        updated_count = 0
        skipped_count = 0

        # ----------------------------------------------------
        # Update existing incidental purchases in each tenant schema
        # ----------------------------------------------------
        for purchase_id, date_created, salon_id in legacy_rows:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.WARNING(
                    f"Skipping IncidentalPurchase {purchase_id}: salon_id={salon_id} has no tenant"
                ))
                continue

            with schema_context(schema):

                # Check if purchase exists in tenant DB
                try:
                    purchase = IncidentalPurchase.objects.get(id=purchase_id)
                except IncidentalPurchase.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] IncidentalPurchase {purchase_id} missing — skipping"
                    ))
                    continue

                # Update only date_created
                IncidentalPurchase.objects.filter(id=purchase_id).update(date_created=date_created)
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated IncidentalPurchase {purchase_id} date_created → {date_created}"
                ))

        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
