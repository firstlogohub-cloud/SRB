from django.core.management.base import BaseCommand
from django.db import connections
from django.contrib.auth import get_user_model
from decimal import Decimal

User = get_user_model()

class Command(BaseCommand):
    help = "Migrate users into public schema (full fields) preserving original IDs"

    def handle(self, *args, **kwargs):
        cursor = connections['legacy'].cursor()
        cursor.execute("""
            SELECT
                id,
                email,
                first_name,
                last_name,
                username,
                phone,
                password,
                is_active,
                is_staff,
                is_superuser,
                cashier_cash
            FROM members_customuser
        """)
        users = cursor.fetchall()

        for (
            user_id,
            email,
            first_name,
            last_name,
            username,
            phone,
            password,
            is_active,
            is_staff,
            is_superuser,
            cashier_cash
        ) in users:

            if User.objects.filter(id=user_id).exists():
                continue

            # Use `id=` to preserve original primary key
            User.objects.create(
                id=user_id,
                email=email,
                username=username,
                first_name = first_name,
                last_name = last_name,
                phone=phone,
                password=password,  # already hashed
                is_active=bool(is_active),
                is_staff=bool(is_staff),
                is_superuser=bool(is_superuser),
                cashier_cash=Decimal(cashier_cash or 0)
            )

            self.stdout.write(
                self.style.SUCCESS(f"User migrated: {email} (id={user_id})")
            )
