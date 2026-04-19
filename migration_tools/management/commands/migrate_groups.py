from django.core.management.base import BaseCommand
from django.db import connections, connection
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError


class Command(BaseCommand):
    help = "Migrate auth_group, auth_permission, and auth_group_permissions from legacy MySQL to Postgres (preserve IDs)"

    def handle(self, *args, **kwargs):
        legacy = connections["legacy"].cursor()

        # -----------------------------
        # 1) Migrate auth_group
        # -----------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Migrating auth_group..."))

        legacy.execute("SELECT id, name FROM auth_group")
        groups = legacy.fetchall()

        for group_id, name in groups:
            if Group.objects.filter(id=group_id).exists():
                self.stdout.write(self.style.WARNING(f"Group already exists: {name} (ID: {group_id})"))
                continue

            try:
                Group.objects.create(id=group_id, name=name)
                self.stdout.write(self.style.SUCCESS(f"Group created: {name} (ID: {group_id})"))
            except IntegrityError:
                self.stdout.write(self.style.ERROR(f"Failed to create group: {name}"))

        # -----------------------------
        # 2) Migrate auth_permission
        # -----------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Migrating auth_permission..."))

        legacy.execute("""
            SELECT id, name, content_type_id, codename
            FROM auth_permission
        """)
        permissions = legacy.fetchall()

        for perm_id, name, content_type_id, codename in permissions:
            if Permission.objects.filter(id=perm_id).exists():
                self.stdout.write(self.style.WARNING(f"Permission exists: {codename} (ID: {perm_id})"))
                continue

            if not ContentType.objects.filter(id=content_type_id).exists():
                self.stdout.write(self.style.ERROR(
                    f"Missing content_type_id={content_type_id} for permission {codename}. Skipping."
                ))
                continue

            try:
                Permission.objects.create(
                    id=perm_id,
                    name=name,
                    content_type_id=content_type_id,
                    codename=codename,
                )
                self.stdout.write(self.style.SUCCESS(f"Permission created: {codename} (ID: {perm_id})"))
            except IntegrityError:
                self.stdout.write(self.style.ERROR(f"Failed to create permission: {codename}"))

        # -----------------------------
        # 3) Migrate auth_group_permissions
        # -----------------------------
        self.stdout.write(self.style.MIGRATE_HEADING("Migrating auth_group_permissions..."))

        legacy.execute("""
            SELECT id, group_id, permission_id
            FROM auth_group_permissions
        """)
        group_perms = legacy.fetchall()

        pg_cursor = connection.cursor()

        for gp_id, group_id, perm_id in group_perms:
            pg_cursor.execute(
                "SELECT 1 FROM auth_group_permissions WHERE id=%s",
                [gp_id]
            )
            if pg_cursor.fetchone():
                self.stdout.write(self.style.WARNING(
                    f"GroupPermission exists (ID: {gp_id})"
                ))
                continue

            if not Group.objects.filter(id=group_id).exists():
                self.stdout.write(self.style.ERROR(
                    f"Missing group_id={group_id} for group_permission ID={gp_id}. Skipping."
                ))
                continue

            if not Permission.objects.filter(id=perm_id).exists():
                self.stdout.write(self.style.ERROR(
                    f"Missing permission_id={perm_id} for group_permission ID={gp_id}. Skipping."
                ))
                continue

            try:
                pg_cursor.execute("""
                    INSERT INTO auth_group_permissions (id, group_id, permission_id)
                    VALUES (%s, %s, %s)
                """, [gp_id, group_id, perm_id])

                self.stdout.write(self.style.SUCCESS(
                    f"GroupPermission created (ID: {gp_id})"
                ))
            except IntegrityError:
                self.stdout.write(self.style.ERROR(
                    f"Failed to create group_permission ID={gp_id}"
                ))

        self.stdout.write(self.style.SUCCESS("Auth migration completed successfully."))
