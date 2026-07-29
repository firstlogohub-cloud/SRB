from django.core.management.base import BaseCommand

from subscriptions.notification_service import seed_subscription_notifications


class Command(BaseCommand):
    help = "Create SRB system notifications for expiring and expired subscriptions."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7, help="Number of days before subscription expiry.")

    def handle(self, *args, **options):
        created = seed_subscription_notifications(days_before=options["days"])
        self.stdout.write(self.style.SUCCESS("Created %s notification(s)." % created))
