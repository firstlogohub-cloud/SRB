from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.test import SimpleTestCase, TestCase, override_settings

from members.models import CustomUser
from subscriptions.models import (
    SRBWhatsAppAutomation,
    SRBWhatsAppCampaign,
    SRBWhatsAppConfig,
    SRBWhatsAppNotificationLog,
    SRBWhatsAppTemplate,
    SRBWhatsAppTemplateCategory,
    Subscription,
)
from subscriptions.forms import (
    SRBWhatsAppAutomationForm,
    SRBWhatsAppCampaignForm,
    SRBWhatsAppConfigForm,
)
from subscriptions.srb_whatsapp import normalize_whatsapp_phone
from subscriptions.srb_whatsapp_errors import SRBWhatsAppError
from subscriptions.srb_whatsapp_message_service import create_manual_campaign
from subscriptions.srb_whatsapp_notification_service import (
    automation_dedupe_key,
    create_automation_logs,
    process_due_automations,
    target_matches_automation_date,
)
from subscriptions.srb_whatsapp_permissions import (
    PERMISSION_ACCESS,
    user_has_srb_whatsapp_permission,
)
from subscriptions.srb_whatsapp_template_service import (
    extract_template_variables,
    render_srb_whatsapp_message,
    validate_template_variables,
)
from tenants.models import Salon


class SRBWhatsAppTemplateServiceTests(SimpleTestCase):
    def test_extracts_and_renders_registered_variables(self):
        body = "مرحبًا {salon_name}، ينتهي الاشتراك في {expiry_date}"
        self.assertEqual(
            extract_template_variables(body),
            ["salon_name", "expiry_date"],
        )
        rendered, values = render_srb_whatsapp_message(
            body,
            {"salon_name": "صالون تجريبي", "expiry_date": "2026-08-01"},
        )
        self.assertNotIn("{salon_name}", rendered)
        self.assertEqual(values["salon_name"], "صالون تجريبي")

    def test_rejects_unknown_variable(self):
        with self.assertRaises(SRBWhatsAppError):
            validate_template_variables("Hello {unknown_value}")

    def test_rejects_missing_variable_value(self):
        with self.assertRaises(SRBWhatsAppError):
            render_srb_whatsapp_message(
                "Hello {salon_name} {branch_name}",
                {"salon_name": "Salon", "branch_name": ""},
            )

    def test_phone_validation_rejects_short_number(self):
        self.assertEqual(normalize_whatsapp_phone("123"), "")
        self.assertEqual(normalize_whatsapp_phone("0501234567"), "+966501234567")


class SRBWhatsAppDatabaseTests(TestCase):
    databases = {"default"}

    def create_salon(self, name, phone):
        salon = Salon(
            schema_name=f"test_{Salon.objects.count() + 1}",
            name=name,
            phone=phone,
        )
        salon.auto_create_schema = False
        salon.save()
        return salon

    def setUp(self):
        self.config = SRBWhatsAppConfig.objects.create(
            provider=SRBWhatsAppConfig.PROVIDER_CARTAT,
            default_country_code="966",
            support_phone="966500000000",
            is_active=True,
        )
        self.category = SRBWhatsAppTemplateCategory.objects.create(
            name="Test",
            slug="test",
        )
        self.template = SRBWhatsAppTemplate.objects.create(
            name="Expiry 30",
            notification_type="expiring_soon",
            category=self.category,
            usage_type=SRBWhatsAppTemplate.USAGE_AUTOMATION,
            body="مرحبًا {salon_name}، فرع {branch_name} ينتهي في {expiry_date}",
            variables=["salon_name", "branch_name", "expiry_date"],
        )
        self.automation = SRBWhatsAppAutomation.objects.create(
            name="Before 30 days",
            event=SRBWhatsAppAutomation.EVENT_EXPIRING,
            template=self.template,
            days_before=30,
        )

    def test_multiple_automations_for_same_event_are_allowed(self):
        second = SRBWhatsAppAutomation.objects.create(
            name="Before 7 days",
            event=SRBWhatsAppAutomation.EVENT_EXPIRING,
            template=self.template,
            days_before=7,
        )
        days = set(
            SRBWhatsAppAutomation.objects.filter(
                event=SRBWhatsAppAutomation.EVENT_EXPIRING
            ).values_list("days_before", flat=True)
        )
        self.assertTrue({30, 7}.issubset(days))
        second.is_active = False
        second.save(update_fields=["is_active"])
        self.assertFalse(second.is_active)

    def test_api_connection_form_only_exposes_cartat_key(self):
        form = SRBWhatsAppConfigForm(instance=self.config)
        self.assertEqual(list(form.fields), ["cartat_access_token"])

    def test_api_connection_form_configures_cartat_internally(self):
        self.config.provider = SRBWhatsAppConfig.PROVIDER_TWILIO
        self.config.cartat_access_token = "old-token"
        self.config.is_active = False
        self.config.save()

        form = SRBWhatsAppConfigForm(
            {"cartat_access_token": "new-token"},
            instance=self.config,
        )
        self.assertTrue(form.is_valid(), form.errors)
        config = form.save()

        self.assertEqual(config.provider, SRBWhatsAppConfig.PROVIDER_CARTAT)
        self.assertEqual(config.cartat_access_token, "new-token")
        self.assertTrue(config.is_active)

    def test_date_matching_is_exact_not_a_range(self):
        target = SimpleNamespace(expiry_date=date.today() + timedelta(days=30))
        self.assertTrue(target_matches_automation_date(target, self.automation))
        target.expiry_date = date.today() + timedelta(days=29)
        self.assertFalse(target_matches_automation_date(target, self.automation))

    def test_fixed_send_date_prevents_processing_on_another_day(self):
        self.automation.send_date = date.today() + timedelta(days=1)
        self.automation.save(update_fields=["send_date"])
        with patch(
            "subscriptions.srb_whatsapp_notification_service.create_automation_logs"
        ) as create_logs:
            result = process_due_automations(today=date.today())
        processed_ids = {
            call.args[0].pk for call in create_logs.call_args_list if call.args
        }
        self.assertNotIn(self.automation.pk, processed_ids)

    def test_dedupe_key_changes_after_new_expiry_date(self):
        salon = SimpleNamespace(id=9)
        subscription = SimpleNamespace(id=10)
        target = SimpleNamespace(
            salon=salon,
            subscription=subscription,
            branch_id=3,
            expiry_date=date(2026, 8, 1),
        )
        first = automation_dedupe_key(self.automation, target)
        target.expiry_date = date(2026, 9, 1)
        second = automation_dedupe_key(self.automation, target)
        self.assertNotEqual(first, second)

    def test_automation_log_is_not_created_twice(self):
        salon = self.create_salon("Salon One", "0501234567")
        subscription = Subscription.objects.create(
            salon=salon,
            branch_id=1,
            date_from=date.today(),
            date_to=date.today() + timedelta(days=30),
            total=Decimal("100"),
        )
        target = SimpleNamespace(
            salon=salon,
            branch_id=1,
            branch_name="Main",
            expiry_date=subscription.date_to,
            subscription=subscription,
            phone="+966501234567",
        )
        with patch(
            "subscriptions.srb_whatsapp_notification_service.collect_subscription_notification_targets",
            return_value=[target],
        ):
            first = create_automation_logs(self.automation)
            second = create_automation_logs(self.automation)
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])

    def test_manual_campaign_keeps_invalid_recipient_and_continues(self):
        valid = self.create_salon("Valid Salon", "0501234567")
        invalid = self.create_salon("Invalid Salon", "")
        campaign = create_manual_campaign(
            name="Test campaign",
            message_type=SRBWhatsAppCampaign.TYPE_GENERAL,
            message_body="مرحبًا {salon_name}",
            user=None,
            salon_ids=[valid.id, invalid.id],
        )
        self.assertEqual(campaign.recipients.count(), 2)
        self.assertEqual(
            campaign.recipients.filter(
                status=SRBWhatsAppNotificationLog.STATUS_SKIPPED
            ).count(),
            1,
        )

    def test_support_group_has_access_without_salon_permissions(self):
        group, _ = Group.objects.get_or_create(name="support")
        user = CustomUser.objects.create_user(
            email="support-test@example.com",
            username="support-test",
            password="password",
        )
        user.groups.add(group)
        self.assertTrue(user_has_srb_whatsapp_permission(user, PERMISSION_ACCESS))

    def test_automatic_and_manual_template_choices_are_strictly_separated(self):
        manual_template = SRBWhatsAppTemplate.objects.create(
            name="Manual only",
            notification_type="general",
            category=self.category,
            usage_type=SRBWhatsAppTemplate.USAGE_MANUAL,
            body="Hello",
        )
        automation_ids = set(
            SRBWhatsAppAutomationForm().fields["template"].queryset.values_list(
                "id", flat=True
            )
        )
        manual_ids = set(
            SRBWhatsAppCampaignForm().fields["template"].queryset.values_list(
                "id", flat=True
            )
        )
        self.assertIn(self.template.id, automation_ids)
        self.assertNotIn(manual_template.id, automation_ids)
        self.assertIn(manual_template.id, manual_ids)
        self.assertNotIn(self.template.id, manual_ids)
