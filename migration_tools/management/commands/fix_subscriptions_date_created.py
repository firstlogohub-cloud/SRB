from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model

from main.models import Branch
from subscriptions.models import Subscription


class Command(BaseCommand):
    help = "Fix Subscription.created_at in tenant schemas using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original Subscription.created_at values from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch Subscription rows from legacy DB
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, created_at, branch_id
            FROM subscriptions_subscription
        """)
        legacy_rows = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {
            tenant.id: tenant.schema_name
            for tenant in TenantModel.objects.all()
            if tenant.schema_name != "public"
        }

        updated_count = 0
        skipped_count = 0

        # ----------------------------------------------------
        # Update existing Subscription rows in each tenant schema
        # ----------------------------------------------------
        for sub_id, created_at, branch_id in legacy_rows:

            # Determine tenant schema by searching for branch inside each tenant
            schema = None
            for salon_id, tenant_schema in salon_to_schema.items():
                with schema_context(tenant_schema):
                    if Branch.objects.filter(id=branch_id).exists():
                        schema = tenant_schema
                        break

            if not schema:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping Subscription {sub_id}: branch_id={branch_id} not found in any tenant"
                ))
                continue

            with schema_context(schema):

                # Check if Subscription exists in tenant DB
                try:
                    Subscription.objects.get(id=sub_id)
                except Subscription.DoesNotExist:
                    skipped_count += 1
                    self.stdout.write(self.style.WARNING(
                        f"[{schema}] Subscription {sub_id} missing — skipping"
                    ))
                    continue

                # Update only created_at
                Subscription.objects.filter(id=sub_id).update(created_at=created_at)
                updated_count += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Subscription {sub_id} created_at → {created_at}"
                ))

        # ----------------------------------------------------
        # Summary
        # ----------------------------------------------------
        self.stdout.write(self.style.SUCCESS(
            f"Fix completed. Updated: {updated_count}, Skipped: {skipped_count}"
        ))
