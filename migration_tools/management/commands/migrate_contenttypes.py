from django.core.management.base import BaseCommand
from django.db import connections, IntegrityError, ProgrammingError, connection

class Command(BaseCommand):
    help = "Migrate django_content_type from legacy DB to new DB (public schema), preserving IDs EXACTLY"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"]
        default = connections["default"]

        self.stdout.write(self.style.WARNING("Starting django_content_type migration (public schema)..."))

        with legacy.cursor() as legacy_cursor, default.cursor() as pg_cursor:

            # ----------------------------------------------------
            # 1. Fetch all rows from legacy DB
            # ----------------------------------------------------
            legacy_cursor.execute("""
                SELECT id, app_label, model
                FROM django_content_type
                ORDER BY id
            """)
            rows = legacy_cursor.fetchall()

            # ----------------------------------------------------
            # 2. DELETE ALL rows from new DB
            # ----------------------------------------------------
            self.stdout.write(self.style.WARNING("Deleting existing rows from public.django_content_type..."))
            # 1. Delete permissions first

            pg_cursor.execute("DELETE FROM auth_group_permissions")
            
            pg_cursor.execute("DELETE FROM auth_permission")

            # 2. Then delete content types
            pg_cursor.execute("DELETE FROM django_content_type")

            # 3. Reset sequence
            pg_cursor.execute("ALTER SEQUENCE django_content_type_id_seq RESTART WITH 1")


            inserted = 0
            skipped = 0

            # ----------------------------------------------------
            # 4. Insert rows with preserved IDs
            # ----------------------------------------------------
            for row_id, app_label, model in rows:
                try:
                    pg_cursor.execute("""
                        INSERT INTO django_content_type (id, app_label, model)
                        VALUES (%s, %s, %s)
                    """, [row_id, app_label, model])

                    inserted += 1

                except (IntegrityError, ProgrammingError):
                    skipped += 1
                    continue

        self.stdout.write(self.style.SUCCESS(
            f"Migration completed. Inserted: {inserted}, Skipped: {skipped}"
        ))
