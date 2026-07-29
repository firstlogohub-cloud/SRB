from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from global_permissions.models import GlobalPermission
from subscriptions.srb_whatsapp_permissions import ALL_SRB_WHATSAPP_PERMISSIONS


class Command(BaseCommand):
    help = "Create SRB WhatsApp permissions and grant them to current support users."

    def handle(self, *args, **options):
        permissions = []
        for codename, name in ALL_SRB_WHATSAPP_PERMISSIONS:
            permission, _created = GlobalPermission.objects.get_or_create(
                codename=codename,
                defaults={"name": name},
            )
            if permission.name != name:
                permission.name = name
                permission.save(update_fields=["name"])
            permissions.append(permission)

        support_group = Group.objects.filter(name="support").first()
        support_users = support_group.user_set.all() if support_group else []
        for permission in permissions:
            permission.user_set.add(*support_users)

        self.stdout.write(
            self.style.SUCCESS(
                f"Synced {len(permissions)} SRB WhatsApp permissions."
            )
        )
