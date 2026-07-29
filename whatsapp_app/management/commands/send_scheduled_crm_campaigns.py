from django.core.management.base import BaseCommand
from django.utils import timezone
from django_tenants.utils import tenant_context

from tenants.models import Salon
from whatsapp_app.models import WhatsAppCampaign
from whatsapp_app.views import _send_campaign_messages


class Command(BaseCommand):
    help = "Send scheduled WhatsApp CRM campaigns that are due."

    def add_arguments(self, parser):
        parser.add_argument("--schema", default="", help="Run for one tenant schema only.")
        parser.add_argument("--dry-run", action="store_true", help="Show due campaigns without sending.")

    def handle(self, *args, **options):
        salons = Salon.objects.all().order_by("schema_name")
        if options["schema"]:
            salons = salons.filter(schema_name=options["schema"])

        processed = 0
        now = timezone.now()
        for salon in salons:
            with tenant_context(salon):
                campaigns = WhatsAppCampaign.objects.filter(
                    tenant=salon,
                    status=WhatsAppCampaign.STATUS_SCHEDULED,
                    scheduled_at__lte=now,
                )
                for campaign in campaigns:
                    if options["dry_run"]:
                        self.stdout.write("%s: %s" % (salon.schema_name, campaign.name))
                    else:
                        _send_campaign_messages(salon, campaign)
                    processed += 1

        self.stdout.write(self.style.SUCCESS("Processed %s scheduled campaign(s)." % processed))
