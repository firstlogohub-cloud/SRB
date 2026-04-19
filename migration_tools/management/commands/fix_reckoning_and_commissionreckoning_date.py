from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context, get_tenant_model
from main.models import Reckoning, CommissionReckoning


class Command(BaseCommand):
    help = "Fix Reckoning.date and CommissionReckoning.date using original values from legacy MySQL"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        TenantModel = get_tenant_model()

        self.stdout.write(self.style.MIGRATE_HEADING(
            "Fetching original Reckoning & CommissionReckoning dates from legacy..."
        ))

        # ----------------------------------------------------
        # Fetch legacy Reckoning
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, date, branch_id
            FROM main_reckoning
        """)
        legacy_reckoning = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch legacy CommissionReckoning
        # ----------------------------------------------------
        legacy.execute("""
            SELECT id, date, branch_id
            FROM main_commissionreckoning
        """)
        legacy_commission = legacy.fetchall()

        # ----------------------------------------------------
        # Fetch branch → salon mapping
        # ----------------------------------------------------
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

        reckoning_updated = 0
        reckoning_skipped = 0
        commission_updated = 0
        commission_skipped = 0

        # ----------------------------------------------------
        # Update Reckoning.date
        # ----------------------------------------------------
        for rid, date_value, branch_id in legacy_reckoning:

            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                reckoning_skipped += 1
                continue

            schema = salon_to_schema.get(salon_id)
            if not schema:
                reckoning_skipped += 1
                continue

            with schema_context(schema):
                try:
                    Reckoning.objects.get(id=rid)
                except Reckoning.DoesNotExist:
                    reckoning_skipped += 1
                    continue

                Reckoning.objects.filter(id=rid).update(date=date_value)
                reckoning_updated += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated Reckoning {rid} date → {date_value}"
                ))

        # ----------------------------------------------------
        # Update CommissionReckoning.date
        # ----------------------------------------------------
        for cid, date_value, branch_id in legacy_commission:

            salon_id = branch_salon_map.get(branch_id)
            if not salon_id:
                commission_skipped += 1
                continue

            schema = salon_to_schema.get(salon_id)
            if not schema:
                commission_skipped += 1
                continue

            with schema_context(schema):
                try:
                    CommissionReckoning.objects.get(id=cid)
                except CommissionReckoning.DoesNotExist:
                    commission_skipped += 1
                    continue

                CommissionReckoning.objects.filter(id=cid).update(date=date_value)
                commission_updated += 1

                self.stdout.write(self.style.SUCCESS(
                    f"[{schema}] Updated CommissionReckoning {cid} date → {date_value}"
                ))

        # ----------------------------------------------------
        # Summary
        # ----------------------------------------------------
        self.stdout.write(self.style.SUCCESS(
            f"Fix completed.\n"
            f"Reckoning updated: {reckoning_updated}, skipped: {reckoning_skipped}\n"
            f"CommissionReckoning updated: {commission_updated}, skipped: {commission_skipped}"
        ))
