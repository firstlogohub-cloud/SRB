from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Customer


class Command(BaseCommand):
    help = "Migrate customers from legacy MySQL into the correct tenant schema based on salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch customers from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching customers from legacy..."))

        legacy.execute("""
            SELECT id, name, phone, salon_id
            FROM main_customer
        """)
        customers = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            # tenant.id == salon_id in legacy DB
            salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert customers into correct tenant schema
        # ----------------------------------------------------
        for cust_id, name, phone, salon_id in customers:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping customer {cust_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            self.stdout.write(self.style.MIGRATE_HEADING(
                f"Migrating customer {cust_id} into tenant schema: {schema}"
            ))

            with schema_context(schema):

                # Skip if exists
                if Customer.objects.filter(id=cust_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Customer exists (ID: {cust_id}) in {schema}"
                    ))
                    continue

                # Create customer (no user, no M2M here)
                Customer.objects.create(
                    id=cust_id,
                    name=name,
                    phone=phone,
                    user_id=None,  # legacy has no user
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Customer created (ID: {cust_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Customer migration completed successfully."))
