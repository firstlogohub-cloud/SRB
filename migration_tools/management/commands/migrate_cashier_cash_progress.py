from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import CashierCashProgress, Shift


class Command(BaseCommand):
    help = (
        "Migrate CashierCashProgress rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "If shift_id is NULL, set NULL. "
        "If shift_id exists in legacy but not in tenant Shift table, skip the row."
    )

    def handle(self, *args, **kwargs):
        legacy = connections['legacy'].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all cashier cash progress rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching cashier cash progress from legacy..."))

        legacy.execute("""
            SELECT id, start_cash_amount, income_amount, feed_amount,
                   purchases_amount, Incidental_purchases_amount,
                   paid_commissions_amount, current_cash_amount,
                   shift_id, branch_id, cashier_feed_id, cashier_deduct_id,
                   date
            FROM main_cashiercashprogress
        """)
        rows = legacy.fetchall()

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
            row_id, start_cash_amount, income_amount, feed_amount,
            purchases_amount, incidental_purchases_amount,
            paid_commissions_amount, current_cash_amount,
            shift_id, branch_id, cashier_feed_id, cashier_deduct_id,
            date
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CashierCashProgress {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping CashierCashProgress {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if CashierCashProgress.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"CashierCashProgress exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # ----------------------------------------------------
                # NEW RULE:
                # If shift_id exists in legacy but NOT in tenant → skip row
                # ----------------------------------------------------
                if shift_id:
                    if not Shift.objects.filter(id=shift_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Skipping CashierCashProgress {row_id}: shift {shift_id} does not exist in {schema}"
                        ))
                        continue

                # If shift_id is NULL → keep it NULL
                shift_id_to_insert = shift_id if shift_id else None

                # Create row (preserve ID)
                CashierCashProgress.objects.create(
                    id=row_id,
                    start_cash_amount=start_cash_amount,
                    income_amount=income_amount,
                    feed_amount=feed_amount,
                    purchases_amount=purchases_amount,
                    Incidental_purchases_amount=incidental_purchases_amount,
                    paid_commissions_amount=paid_commissions_amount,
                    current_cash_amount=current_cash_amount,
                    shift_id=shift_id_to_insert,
                    branch_id=branch_id,
                    cashier_feed_id=cashier_feed_id,
                    cashier_deduct_id=cashier_deduct_id,
                    date=date,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"CashierCashProgress created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("CashierCashProgress migration completed successfully."))
