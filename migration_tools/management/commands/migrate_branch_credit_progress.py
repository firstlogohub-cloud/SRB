from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import BranchCreditProgress, Shift


class Command(BaseCommand):
    help = (
        "Migrate BranchCreditProgress rows from legacy MySQL into the correct tenant schema. "
        "Routing: branch → salon → tenant. "
        "If shift_id exists in legacy but not in tenant Shift table, skip the row."
    )

    def handle(self, *args, **kwargs):
        legacy = connections['legacy'].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch all branch credit progress rows from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching branch credit progress from legacy..."))

        legacy.execute("""
            SELECT id, date, start_credit_amount, credit_payment_total,
                   cash_payment_total, total_income, total_commissions,
                   total_paid_commissions, total_remaining_commissions,
                   total_purchases_amount, total_incidental_purchases_amount,
                   credit, total_deductions, total_cash_feed, final_credit,
                   shift_id, cashier_feed_id, cashier_deduct_id, branch_id
            FROM main_branchcreditprogress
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
            row_id, date, start_credit_amount, credit_payment_total,
            cash_payment_total, total_income, total_commissions,
            total_paid_commissions, total_remaining_commissions,
            total_purchases_amount, total_incidental_purchases_amount,
            credit, total_deductions, total_cash_feed, final_credit,
            shift_id, cashier_feed_id, cashier_deduct_id, branch_id
        ) in rows:

            # Determine salon from branch
            salon_id = branch_salon_map.get(branch_id)

            if not salon_id:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BranchCreditProgress {row_id}: branch {branch_id} has no salon_id"
                ))
                continue

            # Determine tenant schema
            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping BranchCreditProgress {row_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if BranchCreditProgress.objects.filter(id=row_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"BranchCreditProgress exists (ID: {row_id}) in {schema}"
                    ))
                    continue

                # ----------------------------------------------------
                # NEW RULE:
                # If shift_id exists in legacy but NOT in tenant → skip row
                # ----------------------------------------------------
                if shift_id:
                    if not Shift.objects.filter(id=shift_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Skipping BranchCreditProgress {row_id}: shift {shift_id} does not exist in {schema}"
                        ))
                        continue

                # Create row (preserve ID)
                BranchCreditProgress.objects.create(
                    id=row_id,
                    date=date,
                    start_credit_amount=start_credit_amount,
                    credit_payment_total=credit_payment_total,
                    cash_payment_total=cash_payment_total,
                    total_income=total_income,
                    total_commissions=total_commissions,
                    total_paid_commissions=total_paid_commissions,
                    total_remaining_commissions=total_remaining_commissions,
                    total_purchases_amount=total_purchases_amount,
                    total_incidental_purchases_amount=total_incidental_purchases_amount,
                    credit=credit,
                    total_deductions=total_deductions,
                    total_cash_feed=total_cash_feed,
                    final_credit=final_credit,
                    shift_id=shift_id,                     # safe now
                    cashier_feed_id=cashier_feed_id,
                    cashier_deduct_id=cashier_deduct_id,
                    branch_id=branch_id,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"BranchCreditProgress created (ID: {row_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("BranchCreditProgress migration completed successfully."))
