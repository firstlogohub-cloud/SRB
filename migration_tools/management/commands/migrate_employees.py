from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Employee


class Command(BaseCommand):
    help = "Migrate Employee records from legacy MySQL into the correct tenant schema using salon_id (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Fetch employees from legacy DB
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Fetching employees from legacy..."))

        legacy.execute("""
            SELECT id, name, id_number, id_expiration, health_card,
                   health_card_expiration, position, deal_type, salary,
                   commission_type, fixed_commission, daily_commission,
                   monthly_commission, daily_target, monthly_target,
                   product_sale_commission, total_income_target,
                   total_income_commission, id_cost, health_card_cost,
                   insurance_cost, cost_responsible, salon_id, branch_id,
                   join_date, status, booking_enabled
            FROM main_employee
        """)
        employees = legacy.fetchall()

        # ----------------------------------------------------
        # Build mapping: salon_id → tenant schema
        # ----------------------------------------------------
        salon_to_schema = {}
        for tenant in TenantModel.objects.all():
            if tenant.schema_name != "public":
                salon_to_schema[tenant.id] = tenant.schema_name

        # ----------------------------------------------------
        # Insert employees into correct tenant schema
        # ----------------------------------------------------
        for (
            emp_id, name, id_number, id_expiration, health_card,
            health_card_expiration, position, deal_type, salary,
            commission_type, fixed_commission, daily_commission,
            monthly_commission, daily_target, monthly_target,
            product_sale_commission, total_income_target,
            total_income_commission, id_cost, health_card_cost,
            insurance_cost, cost_responsible, salon_id, branch_id,
            join_date, status, booking_enabled
        ) in employees:

            schema = salon_to_schema.get(salon_id)

            if not schema:
                self.stdout.write(self.style.ERROR(
                    f"Skipping Employee {emp_id}: salon_id={salon_id} has no matching tenant"
                ))
                continue

            with schema_context(schema):

                # Skip if exists
                if Employee.objects.filter(id=emp_id).exists():
                    self.stdout.write(self.style.WARNING(
                        f"Employee exists (ID: {emp_id}) in {schema}"
                    ))
                    continue

                # Create employee (preserve ID)
                Employee.objects.create(
                    id=emp_id,
                    name=name,
                    id_number=id_number,
                    id_expiration=id_expiration,
                    health_card=health_card,
                    health_card_expiration=health_card_expiration,
                    position=position,
                    deal_type=deal_type,
                    salary=salary,
                    commission_type=commission_type,
                    fixed_commission=fixed_commission,
                    daily_commission=daily_commission,
                    monthly_commission=monthly_commission,
                    daily_target=daily_target,
                    monthly_target=monthly_target,
                    product_sale_commission=product_sale_commission,
                    total_income_target=total_income_target,
                    total_income_commission=total_income_commission,
                    id_cost=id_cost,
                    health_card_cost=health_card_cost,
                    insurance_cost=insurance_cost,
                    cost_responsible=cost_responsible,
                    branch_id=branch_id,          # raw FK
                    join_date=join_date,
                    status=status,
                    booking_enabled=booking_enabled,
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Employee created (ID: {emp_id}) in {schema}"
                ))

        self.stdout.write(self.style.SUCCESS("Employee migration completed successfully."))
