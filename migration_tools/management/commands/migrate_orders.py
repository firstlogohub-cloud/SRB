from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Order, Customer


class Command(BaseCommand):
    help = "Migrate Order records from legacy MySQL into the correct tenant schema using salon_id (preserve IDs, no FK validation, null customer if missing)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch orders from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching orders from legacy..."))

        legacy.execute("""
            SELECT id, customer_id, user_id, employee_id, representative_employee_id,
                   date_created, vat_amount, total_ex_vat, total, payment_method,
                   discount, tips, tips_payment_method, salon_id, branch_id,
                   invoice_no, employee_commission, representative_commission,
                   branch_manager_commission, shift_id, receipt, profit,
                   is_booking, invoice_number, order_number, status
            FROM main_order
        """)
        orders = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert orders into correct tenant schema
        # ----------------------------------------------------
        for (
            order_id, customer_id, user_id, employee_id, representative_employee_id,
            date_created, vat_amount, total_ex_vat, total, payment_method,
            discount, tips, tips_payment_method, salon_id, branch_id,
            invoice_no, employee_commission, representative_commission,
            branch_manager_commission, shift_id, receipt, profit,
            is_booking, invoice_number, order_number, status
        ) in orders:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping Order {order_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if Order.objects.filter(id=order_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Order exists (ID: {order_id}) in {schema}"
                    ))
                    continue

                # ----------------------------------------------------
                # NEW LOGIC: Check if customer exists in tenant
                # ----------------------------------------------------
                if customer_id:
                    if not Customer.objects.filter(id=customer_id).exists():
                        self.stdout.write(self.style.WARNING(
                            f"Order {order_id}: customer {customer_id} missing in {schema}, setting customer_id=NULL"
                        ))
                        customer_id = None

                # ----------------------------------------------------
                # Create order (preserve ID)
                # ----------------------------------------------------
                Order.objects.create(
                    id=order_id,
                    customer_id=customer_id,                     # may be NULL now
                    user_id=user_id,
                    employee_id=employee_id,
                    representative_employee_id=representative_employee_id,
                    date_created=date_created,
                    vat_amount=vat_amount,
                    total_ex_vat=total_ex_vat,
                    total=total,
                    payment_method=payment_method,
                    discount=discount,
                    tips=tips,
                    tips_payment_method=tips_payment_method,
                    branch_id=branch_id,
                    invoice_no=invoice_no,
                    employee_commission=employee_commission,
                    representative_commission=representative_commission,
                    branch_manager_commission=branch_manager_commission,
                    shift_id=shift_id,
                    receipt=receipt,
                    profit=profit,
                    is_booking=is_booking,
                    invoice_number=invoice_number,
                    order_number=order_number,
                    status=status,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Order created (ID: {order_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Order migration completed successfully."))
