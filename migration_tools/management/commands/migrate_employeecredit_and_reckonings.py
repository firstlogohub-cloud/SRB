from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import (
    EmployeeCredit, CommissionReckoning, Reckoning, Employee, Shift
)


class Command(BaseCommand):
    help = (
        "Migrate EmployeeCredit, CommissionReckoning, and Reckoning "
        "from legacy DB into correct tenant schemas while avoiding circular FK issues. "
        "Skip EmployeeCredit rows where employee_id does not exist in tenant Employee table."
    )

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Load branch → salon mapping
        # ----------------------------------------------------
        legacy.execute("SELECT id, salon_id FROM main_branch")
        branch_salon_map = {b: s for b, s in legacy.fetchall()}

        # ----------------------------------------------------
        # Map salon → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {
            tenant.id: tenant.schema_name
            for tenant in TenantModel.objects.all()
            if tenant.schema_name != "public"
        }

        # ----------------------------------------------------
        # Fetch legacy Reckoning
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, total_dues, total_deductions, total_remainings,
                   date_from, date_to, date, branch_id,
                   cashier_amount_result, cashier_cash_progress_id,
                   branch_credit_progress_id
            FROM main_reckoning
        """)
        reckoning_rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch legacy CommissionReckoning
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, total_dues, total_paid, total_remainings,
                   date_from, date_to, date, branch_id,
                   cashier_cash_progress_id, employee_credit_id
            FROM main_commissionreckoning
        """)
        commission_rows = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch legacy EmployeeCredit
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, employee_id, date, item, advances_and_deductions,
                   current_credit, creditor, debitor, final_credit,
                   branch_id, deduction_id, advance_id, shift_id,
                   commission_reckoning_id, reckoning_id
            FROM main_employeecredit
        """)
        employee_credit_rows = legacy.fetchall()

        # ----------------------------------------------------
        # STEP 1 — Insert Reckoning first
        # ----------------------------------------------------
        for row in reckoning_rows:
            (
                rid, total_dues, total_deductions, total_remainings,
                date_from, date_to, date, branch_id,
                cashier_amount_result, cashier_cash_progress_id,
                branch_credit_progress_id
            ) = row

            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                continue

            schema = salon_to_schema.get(salon_id)
            if not schema:
                continue

            with schema_context(schema):
                if Reckoning.objects.filter(id=rid).exists():
                    continue

                Reckoning.objects.create(
                    id=rid,
                    total_dues=total_dues,
                    total_deductions=total_deductions,
                    total_remainings=total_remainings,
                    date_from=date_from,
                    date_to=date_to,
                    date=date,
                    branch_id=branch_id,
                    cashier_amount_result=cashier_amount_result,
                    cashier_cash_progress_id=cashier_cash_progress_id,
                    branch_credit_progress_id=branch_credit_progress_id,
                )

        # ----------------------------------------------------
        # STEP 2 — Insert CommissionReckoning WITHOUT employee_credit_id
        # ----------------------------------------------------
        for row in commission_rows:
            (
                cid, total_dues, total_paid, total_remainings,
                date_from, date_to, date, branch_id,
                cashier_cash_progress_id, employee_credit_id
            ) = row

            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                continue

            schema = salon_to_schema.get(salon_id)
            if not schema:
                continue

            with schema_context(schema):
                if CommissionReckoning.objects.filter(id=cid).exists():
                    continue

                CommissionReckoning.objects.create(
                    id=cid,
                    total_dues=total_dues,
                    total_paid=total_paid,
                    total_remainings=total_remainings,
                    date_from=date_from,
                    date_to=date_to,
                    date=date,
                    branch_id=branch_id,
                    cashier_cash_progress_id=cashier_cash_progress_id,
                    employee_credit_id=None,
                )

        # ----------------------------------------------------
        # STEP 3 — Insert EmployeeCredit WITHOUT circular FKs
        # ----------------------------------------------------
        for row in employee_credit_rows:
            (
                eid, employee_id, date, item, adv_ded,
                current_credit, creditor, debitor, final_credit,
                branch_id, deduction_id, advance_id, shift_id,
                commission_reckoning_id, reckoning_id
            ) = row

            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                continue

            schema = salon_to_schema.get(salon_id)
            if not schema:
                continue

            with schema_context(schema):

                # RULE 1: skip if employee does not exist
                if employee_id:
                    if not Employee.objects.filter(id=employee_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Skipping EmployeeCredit {eid}: employee {employee_id} not found in {schema}"
                        ))
                        continue

                # RULE 2: skip if shift does not exist
                if shift_id:
                    if not Shift.objects.filter(id=shift_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Skipping EmployeeCredit {eid}: shift {shift_id} not found in {schema}"
                        ))
                        continue

                # Skip if already exists
                if EmployeeCredit.objects.filter(id=eid).exists():
                    continue

                # Create row (preserve ID)
                EmployeeCredit.objects.create(
                    id=eid,
                    employee_id=employee_id,
                    date=date,
                    item=item,
                    advances_and_deductions=adv_ded,
                    current_credit=current_credit,
                    creditor=creditor,
                    debitor=debitor,
                    final_credit=final_credit,
                    branch_id=branch_id,
                    deduction_id=deduction_id,
                    advance_id=advance_id,
                    shift_id=shift_id,
                    commission_reckoning_id=None,
                    reckoning_id=None,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"EmployeeCredit created (ID: {eid}) in {schema}"
                ))

        # ----------------------------------------------------
        # STEP 4 — Fix circular FKs
        # ----------------------------------------------------
        for row in employee_credit_rows:
            (
                eid, employee_id, _, _, _, _, _, _, _,
                branch_id, _, _, _, commission_reckoning_id, reckoning_id
            ) = row

            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                continue

            schema = salon_to_schema.get(salon_id)
            if not schema:
                continue

            with schema_context(schema):

                ec = EmployeeCredit.objects.filter(id=eid).first()
                if not ec:
                    continue

                if commission_reckoning_id:
                    if CommissionReckoning.objects.filter(id=commission_reckoning_id).exists():
                        ec.commission_reckoning_id = commission_reckoning_id

                if reckoning_id:
                    if Reckoning.objects.filter(id=reckoning_id).exists():
                        ec.reckoning_id = reckoning_id

                ec.save()

                if commission_reckoning_id:
                    cr = CommissionReckoning.objects.filter(id=commission_reckoning_id).first()
                    if cr:
                        cr.employee_credit_id = eid
                        cr.save()

        self.stdout.write(self.style.SUCCESS(
            "EmployeeCredit, CommissionReckoning, and Reckoning migration completed successfully."
        ))
