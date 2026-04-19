from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import IncidentalPurchase


class Command(BaseCommand):
    help = "Migrate IncidentalPurchase records from legacy MySQL into the correct tenant schema using salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch incidental purchases from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching incidental purchases from legacy..."))

        legacy.execute("""
            SELECT id, provider_id, user_id, date_created, vat_status,
                   vat_amount, total_ex_vat, total, discount,
                   salon_id, branch_id, shift_id
            FROM main_incidentalpurchase
        """)
        purchases = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert incidental purchases into correct tenant schema
        # ----------------------------------------------------
        for (
            purchase_id, provider_id, user_id, date_created, vat_status,
            vat_amount, total_ex_vat, total, discount,
            salon_id, branch_id, shift_id
        ) in purchases:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping IncidentalPurchase {purchase_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if IncidentalPurchase.objects.filter(id=purchase_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"IncidentalPurchase exists (ID: {purchase_id}) in {schema}"
                    ))
                    continue

                # Create incidental purchase (preserve ID)
                IncidentalPurchase.objects.create(
                    id=purchase_id,
                    provider_id=provider_id,   # raw FK
                    user_id=user_id,           # raw FK (new field)
                    date_created=date_created,
                    vat_status=vat_status,
                    vat_amount=vat_amount,
                    total_ex_vat=total_ex_vat,
                    total=total,
                    discount=discount,
                    branch_id=branch_id,       # raw FK
                    shift_id=shift_id,         # raw FK
                )

                self.stdout.write(self.style.SUCCESS(
                    f"IncidentalPurchase created (ID: {purchase_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("IncidentalPurchase migration completed successfully."))
