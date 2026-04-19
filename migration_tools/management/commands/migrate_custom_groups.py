from django.core.management.base import BaseCommand
from django.db import connections, connection
from django.db import IntegrityError


class Command(BaseCommand):
    help = "Migrate members_customuser_groups and members_customuser_user_permissions from legacy MySQL to Postgres (preserve IDs, no FK validation)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()
        pg_cursor = connection.cursor()

        # ----------------------------------------------------
        # 1) Migrate members_customuser_groups
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Migrating members_customuser_groups..."))

        legacy.execute("""
            SELECT id, customuser_id, group_id
            FROM members_customuser_groups
        """)
        rows = legacy.fetchall()

        for row_id, user_id, group_id in rows:

            # Skip if exists
            pg_cursor.execute(
                "SELECT 1 FROM members_customuser_groups WHERE id=%s",
                [row_id]
            )
            if pg_cursor.fetchone():
                self.stdout.write(self.style.WARNING(
                    f"UserGroup exists (ID: {row_id})"
                ))
                continue

            try:
                pg_cursor.execute("""
                    INSERT INTO members_customuser_groups (id, customuser_id, group_id)
                    VALUES (%s, %s, %s)
                """, [row_id, user_id, group_id])

                self.stdout.write(self.style.SUCCESS(
                    f"UserGroup created (ID: {row_id})"
                ))
            except IntegrityError:
                self.stdout.write(self.style.ERROR(
                    f"Failed to create UserGroup ID={row_id}"
                ))

        # ----------------------------------------------------
        # 2) Migrate members_customuser_user_permissions
        # ----------------------------------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Migrating members_customuser_user_permissions..."))

        legacy.execute("""
            SELECT id, customuser_id, permission_id
            FROM members_customuser_user_permissions
        """)
        rows = legacy.fetchall()

        for row_id, user_id, perm_id in rows:

            # Skip if exists
            pg_cursor.execute(
                "SELECT 1 FROM members_customuser_user_permissions WHERE id=%s",
                [row_id]
            )
            if pg_cursor.fetchone():
                self.stdout.write(self.style.WARNING(
                    f"UserPermission exists (ID: {row_id})"
                ))
                continue

            try:
                pg_cursor.execute("""
                    INSERT INTO members_customuser_user_permissions (id, customuser_id, permission_id)
                    VALUES (%s, %s, %s)
                """, [row_id, user_id, perm_id])

                self.stdout.write(self.style.SUCCESS(
                    f"UserPermission created (ID: {row_id})"
                ))
            except IntegrityError:
                self.stdout.write(self.style.ERROR(
                    f"Failed to create UserPermission ID={row_id}"
                ))

        self.stdout.write(self.style.SUCCESS("CustomUser relations migration completed successfully."))
