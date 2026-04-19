from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Product


class Command(BaseCommand):
    help = "Migrate Product records from legacy MySQL into the correct tenant schema using branch.salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch products from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching products from legacy..."))

        legacy.execute("""
            SELECT id, name, image, unit_type, carton_items_count,
                   sale_price, purchase_price, branch_id
            FROM main_product
        """)
        products = legacy.fetchall()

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
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert products into correct tenant schema
        # ----------------------------------------------------
        for (
            prod_id, name, image_path, unit_type, carton_items_count,
            sale_price, purchase_price, branch_id
        ) in products:

            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping product {prod_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping product {prod_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if Product.objects.filter(id=prod_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Product exists (ID: {prod_id}) in {schema}"
                    ))
                    continue

                # Create product (preserve ID)
                Product.objects.create(
                    id=prod_id,
                    name=name,
                    image=image_path,  # store same file path string
                    unit_type=unit_type,
                    carton_items_count=carton_items_count,
                    sale_price=sale_price,
                    purchase_price=purchase_price,
                    branch_id=branch_id,  # raw FK, no validation
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Product created (ID: {prod_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Product migration completed successfully."))
