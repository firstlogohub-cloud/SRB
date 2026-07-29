from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from redis import Redis
from rq import Queue

from subscriptions.srb_whatsapp_notification_service import process_due_automations
from subscriptions.tasks import send_srb_whatsapp_notification_task


class Command(BaseCommand):
    help = "Process all active SRB WhatsApp automations configured in the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sync",
            action="store_true",
            help="Send immediately without Redis/RQ.",
        )
        parser.add_argument(
            "--date",
            default="",
            help="Optional processing date in YYYY-MM-DD format for local verification.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Create no messages; only report the number of active automations.",
        )

    def handle(self, *args, **options):
        process_date = None
        if options["date"]:
            try:
                process_date = datetime.strptime(options["date"], "%Y-%m-%d").date()
            except ValueError:
                raise CommandError("--date must use YYYY-MM-DD format.")

        if options["dry_run"]:
            from subscriptions.models import SRBWhatsAppAutomation

            count = SRBWhatsAppAutomation.objects.filter(
                is_active=True,
                auto_send=True,
                template__is_active=True,
                template__is_deleted=False,
            ).count()
            self.stdout.write(self.style.SUCCESS(f"{count} active automation(s)."))
            return

        if options["sync"]:
            enqueue_callback = lambda log: send_srb_whatsapp_notification_task(log.id)
        else:
            redis_url = getattr(settings, "REDIS_URL", "redis://127.0.0.1:6379/0")
            queue = Queue(connection=Redis.from_url(redis_url))
            enqueue_callback = lambda log: queue.enqueue(
                send_srb_whatsapp_notification_task,
                log.id,
            )

        results = process_due_automations(
            enqueue_callback=enqueue_callback,
            today=process_date,
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Processed %(automations)s automation(s): %(prepared)s prepared, "
                "%(queued)s queued, %(skipped)s skipped." % results
            )
        )
