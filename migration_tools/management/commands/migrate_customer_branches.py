from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Customer, Branch


class Command(BaseCommand):
    help = "Migrate Customer ↔ Branch M2M relations from legacy MySQL into the correct tenant schema using branch.salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all M2M rows from legacy
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching M2M rows from legacy..."))

        legacy.execute("""
            SELECT id, customer_id, branch_id
            FROM main_customer_branch
        """)
        m2m_rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch branch → salon mapping from legacy
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching branch → salon mapping..."))

        legacy.execute("""
            SELECT id, salon_id
            FROM main_branch
        """)
        branch_salon_map = {branch_id: salon_id for branch_id, salon_id in legacy.fetchall()}

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert M2M rows into correct tenant schema
        # ----------------------------------------------------
        for m2m_id, customer_id, branch_id in m2m_rows:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping M2M ID={m2m_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping M2M ID={m2m_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Check if customer exists in this tenant
                try:
                    customer = Customer.objects.get(id=customer_id)
                except Customer.DoesNotExist:
                    self.stdout.write(self.style.WARNING(
                        f"Customer {customer_id} missing in {schema}, skipping M2M ID={m2m_id}"
                    ))
                    continue

                # Check if M2M row already exists
                from django.db import connection
                cursor = connection.cursor()
                cursor.execute(
                    "SELECT 1 FROM main_customer_branch WHERE id=%s",
                    [m2m_id]
                )
                if cursor.fetchone():
                    self.stdout.write(self.style.WARNING(
                        f"M2M row exists (ID: {m2m_id}) in {schema}"
                    ))
                    continue

                # Insert raw M2M row (preserve ID)
                try:
                    cursor.execute("""
                        INSERT INTO main_customer_branch (id, customer_id, branch_id)
                        VALUES (%s, %s, %s)
                    """, [m2m_id, customer_id, branch_id])

                    self.stdout.write(self.style.SUCCESS(
                        f"M2M row created (ID: {m2m_id}) in {schema}"
                    ))
                except Exception:
                    self.stdout.write(self.style.ERROR(
                        f"Failed to insert M2M ID={m2m_id} into {schema}"
                    ))

        self.stdout.write(self.style.SUCCESS("Customer-branch M2M migration completed successfully."))
