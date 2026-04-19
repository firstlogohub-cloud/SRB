from django.core.management.base import BaseCommand
from django.db import connection
from django_tenants.utils import get_tenant_model, schema_context


class Command(BaseCommand):
    help = "Fix all PostgreSQL sequences for ALL schemas (public + tenants)."

    def handle(self, *args, **kwargs):
        TenantModel = get_tenant_model()

        # ----------------------------------------------------
        # Build list of ALL schemas (public + tenants)
        # ----------------------------------------------------
        schemas = ["public"] + [
            tenant.schema_name
            for tenant in TenantModel.objects.all()
        ]

        for schema in schemas:
            self.stdout.write(self.style.MIGRATE_HEADING(f"Fixing sequences for schema: {schema}"))

            with schema_context(schema):
                with connection.cursor() as cursor:

                    # ----------------------------------------------------
                    # 1. Get all sequences in this schema
                    # ----------------------------------------------------
                    cursor.execute("""
                        SELECT sequence_name
                        FROM information_schema.sequences
                        WHERE sequence_schema = %s
                    """, [schema])
                    sequences = cursor.fetchall()

                    for (sequence_name,) in sequences:

                        # Convert sequence → table name
                        # Example: orders_id_seq → orders
                        table_name = sequence_name.replace("_id_seq", "")

                        # ----------------------------------------------------
                        # 2. Check if table exists
                        # ----------------------------------------------------
                        cursor.execute("""
                            SELECT EXISTS (
                                SELECT 1
                                FROM information_schema.tables
                                WHERE table_schema = %s
                                AND table_name = %s
                            )
                        """, [schema, table_name])
                        exists = cursor.fetchone()[0]

                        if not exists:
                            continue

                        # ----------------------------------------------------
                        # 3. Fix sequence = MAX(id)
                        # ----------------------------------------------------
                        try:
                            cursor.execute(f"""
                                SELECT setval(
                                    '{schema}.{sequence_name}',
                                    COALESCE((SELECT MAX(id) FROM {schema}.{table_name}), 1),
                                    true
                                );
                            """)

                            self.stdout.write(self.style.SUCCESS(
                                f"Fixed: {schema}.{sequence_name} → {table_name}"
                            ))

                        except Exception as e:
                            self.stdout.write(self.style.ERROR(
                                f"Failed: {schema}.{sequence_name} ({e})"
                            ))

        self.stdout.write(self.style.SUCCESS("All sequences fixed successfully."))
