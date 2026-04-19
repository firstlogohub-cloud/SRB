from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context

class Command(BaseCommand):
    help = "Force-migrate auth_permission from legacy DB to PUBLIC schema, ignoring FK constraints"

    def handle(self, *args, **kwargs):
        legacy = connections['legacy']
        default = connections['default']

        self.stdout.write(self.style.WARNING("Starting FORCE migration of auth_permission..."))

        with schema_context('public'):
            with legacy.cursor() as legacy_cursor, default.cursor() as default_cursor:

                # 1. Fetch legacy permissions
                legacy_cursor.execute("""
                    SELECT id, name, content_type_id, codename
                    FROM auth_permission
                    ORDER BY id
                """)
                rows = legacy_cursor.fetchall()
                legacy_count = len(rows)

                # 2. Delete dependent tables (but NOT auth_group)
                default_cursor.execute("DELETE FROM auth_group_permissions")
                default_cursor.execute("DELETE FROM members_customuser_user_permissions")
                default_cursor.execute("DELETE FROM auth_permission")

                # 3. Disable FK checks
                default_cursor.execute("SET session_replication_role = 'replica'")

                inserted = 0
                skipped = 0

                # 4. Insert all rows WITHOUT FK validation
                for row in rows:
                    try:
                        default_cursor.execute("""
                            INSERT INTO auth_permission (id, name, content_type_id, codename)
                            VALUES (%s, %s, %s, %s)
                        """, row)
                        inserted += 1
                    except Exception as e:
                        skipped += 1
                        if skipped <= 10:
                            self.stdout.write(self.style.ERROR(
                                f"SKIPPED ID={row[0]}, ERROR={e}"
                            ))

                # 5. Re-enable FK checks
                default_cursor.execute("SET session_replication_role = 'origin'")

                # 6. Reset sequence
                default_cursor.execute("SELECT MAX(id) FROM auth_permission")
                max_id = default_cursor.fetchone()[0] or 0
                next_id = max_id + 1 if max_id > 0 else 1

                seq_name = "public.auth_permission_id_seq"
                default_cursor.execute(
                    f"SELECT setval('{seq_name}', %s, false)",
                    [next_id]
                )

        self.stdout.write(self.style.SUCCESS(
            f"FORCE migration completed. Legacy count: {legacy_count}, "
            f"Inserted: {inserted}, Skipped: {skipped}. Sequence reset to {next_id}."
        ))
