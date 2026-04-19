from django.core.management.base import BaseCommand
from django.db import connections, transaction
from django.contrib.auth import get_user_model
from django_tenants.utils import schema_context

User = get_user_model()


class Command(BaseCommand):
    help = "Migrate user-branch M2M table into CustomUser.branch_ids (JSONField)"

    def handle(self, *args, **options):
        self.stdout.write("Starting user → branch_ids migration")

        legacy_cursor = connections["legacy"].cursor()

        # 1️⃣ Fetch legacy M2M relations
        legacy_cursor.execute("""
            SELECT
                customuser_id,
                branch_id
            FROM members_customuser_branch
            ORDER BY customuser_id
        """)
        rows = legacy_cursor.fetchall()

        self.stdout.write(f"Found {len(rows)} user-branch relations")

        # 2️⃣ Aggregate branches per user
        user_branches = {}

        for user_id, branch_id in rows:
            user_branches.setdefault(user_id, set()).add(branch_id)

        migrated = 0
        skipped = 0

        # 3️⃣ Always operate in PUBLIC schema
        with schema_context("public"):
            for user_id, branch_ids in user_branches.items():

                try:
                    user = User.objects.get(id=user_id)
                except User.DoesNotExist:
                    self.stdout.write(
                        self.style.WARNING(f"User {user_id} not found → skipped")
                    )
                    skipped += 1
                    continue

                # Merge with existing data safely
                existing = set(user.branch_ids or [])
                combined = sorted(existing.union(branch_ids))

                if existing == set(combined):
                    continue  # nothing new

                user.branch_ids = combined
                user.save(update_fields=["branch_ids"])

                migrated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Migration complete: {migrated} users updated, {skipped} skipped"
            )
        )
