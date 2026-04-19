from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import AssetExpense


class Command(BaseCommand):
    help = (
        "Migrate AssetExpense rows from legacy MySQL into the correct tenant schema. "
        "Routing: asset → branch → salon → tenant. "
        "Skip rows where asset is NULL or tenant cannot be determined."
    )

    def handle(self, *args, **kwargs):
        legacy = connections['legacy'].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all asset expenses from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching asset expenses from legacy..."))

        legacy.execute("""
            SELECT id, date, asset_id, cost, quantity
            FROM main_assetexpense
        """)
        rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch asset → branch mapping
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching asset → branch mapping..."))

        legacy.execute("""
            SELECT id, branch_id
            FROM main_asset
        """)
        asset_branch_map = {asset_id: branch_id for asset_id, branch_id in legacy.fetchall()}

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
        for (row_id, date, asset_id, cost, quantity) in rows:

            # asset is required to determine tenant
            if not asset_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping AssetExpense {row_id}: asset is NULL"
                ))
                continue

            # Determine branch from asset
            branch_id = asset_branch_map.get(asset_id)

            if not branch_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping AssetExpense {row_id}: asset {asset_id} has no branch_id"
                ))
                continue

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping AssetExpense {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping AssetExpense {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            # ----------------------------------------------------
            # Insert into tenant schema
            # ----------------------------------------------------
            with schema_context(schema):

                # Skip if exists
                if AssetExpense.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"AssetExpense exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # Create row (preserve ID)
                AssetExpense.objects.create(
                    id=row_id,
                    date=date,
                    asset_id=asset_id,   # raw FK
                    cost=cost,
                    quantity=quantity,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"AssetExpense created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("AssetExpense migration completed successfully."))
