from django.core.management.base import BaseCommand
from django.db import connections
from django.contrib.auth import get_user_model
from tenants.models import Salon

User = get_user_model()

class Command(BaseCommand):
    help = "Link users to their salons (public schema) preserving user IDs"

    def handle(self, *args, **kwargs):
        # Query legacy MySQL users table
        cursor = connections['legacy'].cursor()
        cursor.execute("""
            SELECT id, email, salon_id
            FROM members_customuser
            WHERE salon_id IS NOT NULL
        """)
        rows = cursor.fetchall()

        for user_id, email, salon_id in rows:
            try:
                # Get the user in the shared schema
                user = User.objects.get(id=user_id)
                # Get the salon (shared schema) by preserved ID
                salon = Salon.objects.get(id=salon_id)
            except (User.DoesNotExist, Salon.DoesNotExist):
                self.stdout.write(
                    self.style.WARNING(f"Skipping: user {email} or salon {salon_id} not found")
                )
                continue

            # Set FK
            user.user_salon = salon
            user.save(update_fields=["user_salon"])

            self.stdout.write(
                self.style.SUCCESS(f"Linked user {email} (ID: {user_id}) → salon {salon.name} (ID: {salon_id})")
            )
