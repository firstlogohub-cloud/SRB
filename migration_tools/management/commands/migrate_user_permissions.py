from django.core.management.base import BaseCommand
from django.db import connections, ProgrammingError, IntegrityError

class Command(BaseCommand):
    help = "Migrate custom user permissions from legacy DB to new DB safely"

    def handle(self, *args, **kwargs):
        legacy = connections['legacy']
        default = connections['default']

        self.stdout.write(self.style.WARNING("Starting migration of custom user permissions..."))

        with legacy.cursor() as legacy_cursor, default.cursor() as default_cursor:

            # Fetch all rows from legacy table
            legacy_cursor.execute("""
                SELECT customuser_id, permission_id
                FROM members_customuser_user_permissions
            """)
            rows = legacy_cursor.fetchall()

            inserted = 0
            skipped = 0

            for customuser_id, permission_id in rows:

                try:
                    # -----------------------------------------
                    # 1. Check if permission exists in new DB
                    # -----------------------------------------
                    default_cursor.execute("""
                        SELECT 1 FROM auth_permission WHERE id = %s
                    """, [permission_id])
                    if not default_cursor.fetchone():
                        skipped += 1
                        continue

                    # -----------------------------------------
                    # 2. Check if user exists in new DB
                    # -----------------------------------------
                    default_cursor.execute("""
                        SELECT 1 FROM members_customuser WHERE id = %s
                    """, [customuser_id])
                    if not default_cursor.fetchone():
                        skipped += 1
                        continue

                    # -----------------------------------------
                    # 3. Check if record already exists
                    # -----------------------------------------
                    default_cursor.execute("""
                        SELECT 1 FROM members_customuser_user_permissions
                        WHERE customuser_id = %s AND permission_id = %s
                    """, [customuser_id, permission_id])
                    if default_cursor.fetchone():
                        continue

                    # -----------------------------------------
                    # 4. Insert into new DB
                    # -----------------------------------------
                    default_cursor.execute("""
                        INSERT INTO members_customuser_user_permissions (customuser_id, permission_id)
                        VALUES (%s, %s)
                    """, [customuser_id, permission_id])

                    inserted += 1

                except (ProgrammingError, IntegrityError):
                    skipped += 1
                    continue

        self.stdout.write(self.style.SUCCESS(
            f"Migration completed. Inserted: {inserted}, Skipped: {skipped}"
        ))
