from django.core.management.base import BaseCommand
from django.db import connections
from django_tenants.utils import schema_context

class Command(BaseCommand):
    help = "Migrate members_customuser_user_permissions from legacy DB to PUBLIC schema, preserving IDs and ignoring FK constraints"

    def handle(self, *args, **kwargs):
        legacy = connections['legacy']     # old DB
        default = connections['default']   # new DB (public schema)

        self.stdout.write(self.style.WARNING("Starting migration of members_customuser_user_permissions into PUBLIC schema..."))

        with schema_context('public'):
            with legacy.cursor() as legacy_cursor, default.cursor() as default_cursor:

                # ----------------------------------------------------
                # 1. Fetch all rows from legacy DB
                # ----------------------------------------------------
                legacy_cursor.execute("""
                    SELECT id, customuser_id, permission_id
                    FROM members_customuser_user_permissions
                    ORDER BY id
                """)
                rows = legacy_cursor.fetchall()
                legacy_count = len(rows)

                # ----------------------------------------------------
                # 2. Delete existing rows (FK-safe)
                # ----------------------------------------------------
                default_cursor.execute("DELETE FROM members_customuser_user_permissions")

                # ----------------------------------------------------
                # 3. Disable FK checks
                # ----------------------------------------------------
                default_cursor.execute("SET session_replication_role = 'replica'")

                inserted = 0
                skipped = 0

                # ----------------------------------------------------
                # 4. Insert all rows with preserved IDs
                # ----------------------------------------------------
                for row in rows:
                    try:
                        default_cursor.execute("""
                            INSERT INTO members_customuser_user_permissions (id, customuser_id, permission_id)
                            VALUES (%s, %s, %s)
                        """, row)
                        inserted += 1
                    except Exception as e:
                        skipped += 1
                        if skipped <= 10:
                            self.stdout.write(self.style.ERROR(
                                f"SKIPPED ID={row[0]}, customuser={row[1]}, perm={row[2]}, ERROR={e}"
                            ))
                        continue

                # ----------------------------------------------------
                # 5. Re-enable FK checks
                # ----------------------------------------------------
                default_cursor.execute("SET session_replication_role = 'origin'")

                # ----------------------------------------------------
                # 6. Reset sequence
                # ----------------------------------------------------
                default_cursor.execute("SELECT MAX(id) FROM members_customuser_user_permissions")
                max_id = default_cursor.fetchone()[0] or 0
                next_id = max_id + 1 if max_id > 0 else 1

                seq_name = "public.members_customuser_user_permissions_id_seq"
                default_cursor.execute(
                    f"SELECT setval('{seq_name}', %s, false)",
                    [next_id]
                )

        self.stdout.write(self.style.SUCCESS(
            f"Migration completed. Legacy count: {legacy_count}, "
            f"Inserted: {inserted}, Skipped: {skipped}. "
            f"Sequence reset to {next_id}."
        ))
