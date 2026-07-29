from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django_tenants.utils import tenant_context

from bookings.models import Bookings
from main.models import Branch, Customer
from tenants.models import Salon
from whatsapp_app.crm import INACTIVE_CUSTOMERS_FILTER, get_crm_customers, marketing_allowed_customers
from whatsapp_app.models import WhatsAppBusinessMessageLog, WhatsAppCRMSettings
from whatsapp_app.tasks import send_whatsapp_message_task


class Command(BaseCommand):
    help = "Run WhatsApp CRM automations for after-visit, inactive customers, and birthdays."

    def add_arguments(self, parser):
        parser.add_argument("--schema", default="", help="Run for one tenant schema only.")
        parser.add_argument("--dry-run", action="store_true", help="Show planned messages without creating logs.")
        parser.add_argument("--send", action="store_true", help="Send immediately after creating logs.")

    def handle(self, *args, **options):
        salons = Salon.objects.all().order_by("schema_name")
        if options["schema"]:
            salons = salons.filter(schema_name=options["schema"])

        total = 0
        for salon in salons:
            with tenant_context(salon):
                crm_settings, _ = WhatsAppCRMSettings.objects.get_or_create(tenant=salon)
                if not crm_settings.channel_whatsapp:
                    continue

                for branch in Branch.objects.filter(status=True).order_by("id"):
                    total += self._run_branch(salon, branch, crm_settings, options)

        self.stdout.write(self.style.SUCCESS("Prepared %s CRM automation message(s)." % total))

    def _run_branch(self, salon, branch, crm_settings, options):
        planned = []
        today = date.today()

        if crm_settings.after_visit_enabled:
            target_date = today - timedelta(days=crm_settings.after_visit_days)
            customer_ids = (
                Bookings.objects.filter(branch=branch, status=True, appointment_date=target_date)
                .exclude(customer__isnull=True)
                .values_list("customer_id", flat=True)
                .distinct()
            )
            planned.extend(
                (customer, crm_settings.after_visit_message, "after_visit")
                for customer in Customer.objects.filter(id__in=customer_ids)
            )

        if crm_settings.inactive_enabled:
            inactive_qs = get_crm_customers(
                branch.id,
                INACTIVE_CUSTOMERS_FILTER,
                days=crm_settings.inactive_days,
            )
            planned.extend((customer, crm_settings.inactive_message, "inactive") for customer in inactive_qs)

        if crm_settings.birthday_enabled:
            birthday_qs = Customer.objects.filter(
                branch=branch,
                birth_date__month=today.month,
                birth_date__day=today.day,
            )
            planned.extend((customer, crm_settings.birthday_message, "birthday") for customer in birthday_qs)

        if crm_settings.respect_opt_out:
            allowed_ids = set(marketing_allowed_customers(Customer.objects.filter(branch=branch)).values_list("id", flat=True))
            planned = [item for item in planned if item[0].id in allowed_ids]

        sent = 0
        for customer, message, automation_type in planned:
            if not message:
                continue
            if options["dry_run"]:
                self.stdout.write(
                    "%s / branch %s / %s: %s"
                    % (salon.schema_name, branch.id, automation_type, customer.phone)
                )
                sent += 1
                continue
            if self._already_logged_today(salon, customer.phone, message, automation_type):
                continue
            log = WhatsAppBusinessMessageLog.objects.create(
                tenant=salon,
                to_phone=customer.phone,
                template="text_message",
                body=message,
                variables={"body_params": [message], "automation": automation_type},
            )
            if options["send"]:
                send_whatsapp_message_task(salon.schema_name, log.id)
            sent += 1
        return sent

    def _already_logged_today(self, salon, phone, message, automation_type):
        return WhatsAppBusinessMessageLog.objects.filter(
            tenant=salon,
            to_phone=phone,
            body=message,
            variables__automation=automation_type,
            created_at__date=date.today(),
        ).exists()
