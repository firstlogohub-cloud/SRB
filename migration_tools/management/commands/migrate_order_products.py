from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import OrderProduct, Order


class Command(BaseCommand):
    help = (
        "Migrate OrderProduct rows from legacy MySQL into the correct tenant schema. "
        "Primary routing: product → branch → salon. "
        "Fallback routing: order → branch → salon. "
        "Skip rows if the referenced order does not exist in the tenant."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch ALL order-product rows from legacy
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching order products from legacy..."))

        legacy.execute("""
            SELECT id, product_id, product_name, order_id,
                   quantity, sale_price, discount, price_after_discount
            FROM main_order_product
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch product → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching product → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_product
        """)
        product_branch_map = {prod_id: branch_id for prod_id, branch_id in legacy.fetchall()}

        # ----------------------------------------------------
        # Fetch order → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching order → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_order
        """)
        order_branch_map = {order_id: branch_id for order_id, branch_id in legacy.fetchall()}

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
            row_id, product_id, product_name, order_id,
            quantity, sale_price, discount, price_after_discount
        ) in rows:

            # ----------------------------------------------------
            # Determine branch using product (preferred)
            # ----------------------------------------------------
            branch_id = None

            if product_id:
                branch_id = product_branch_map.get(product_id)

            # ----------------------------------------------------
            # Fallback: determine branch using order
            # ----------------------------------------------------
            if not branch_id:
                branch_id = order_branch_map.get(order_id)

            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping OrderProduct {row_id}: cannot determine branch (product={product_id}, order={order_id})"
                ))
                continue

            # Determine salon
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping OrderProduct {row_id}: branch {branch_id} has no salon_id in legacy"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping OrderProduct {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if OrderProduct.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"OrderProduct exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # ----------------------------------------------------
                # NEW RULE: Skip if order does NOT exist in this tenant
                # ----------------------------------------------------
                if not Order.objects.filter(id=order_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Skipping OrderProduct {row_id}: order {order_id} does not exist in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                OrderProduct.objects.create(
                    id=row_id,
                    product_id=product_id,
                    product_name=product_name,
                    order_id=order_id,
                    quantity=quantity,
                    sale_price=sale_price,
                    discount=discount,
                    price_after_discount=price_after_discount,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"OrderProduct created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("OrderProduct migration completed successfully."))
