from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import PurchaseProduct


class Command(BaseCommand):
    help = "Migrate PurchaseProduct rows from legacy MySQL into the correct tenant schema using purchase.branch → branch.salon (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch purchase-product rows from legacy
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching purchase products from legacy..."))

        legacy.execute("""
            SELECT id, product_id, product_name, purchase_id,
                   quantity, price
            FROM main_purchase_product
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch purchase → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching purchase → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_purchase
        """)
        purchase_branch_map = {purchase_id: branch_id for purchase_id, branch_id in legacy.fetchall()}

        # ----------------------------------------------------
        # Fetch branch → salon mapping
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
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert rows into correct tenant schema
        # ----------------------------------------------------
        for (
            row_id, product_id, product_name,
            purchase_id, quantity, price
        ) in rows:

            # Determine branch from purchase
            branch_id = purchase_branch_map.get(purchase_id)

            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping row {row_id}: purchase {purchase_id} has no branch_id in legacy"
                ))
                continue

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping row {row_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping row {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # Insert into tenant schema
            with schema_context(schema):

                # Skip if exists
                if PurchaseProduct.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"PurchaseProduct exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                PurchaseProduct.objects.create(
                    id=row_id,
                    product_id=product_id,               # raw FK
                    product_name=product_name,
                    purchase_id=purchase_id,             # raw FK
                    quantity=quantity,
                    price=price,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"PurchaseProduct created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("PurchaseProduct migration completed successfully."))
