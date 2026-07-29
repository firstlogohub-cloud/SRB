from django.utils import timezone

from .models import SRBWhatsAppCampaignRecipient, SRBWhatsAppNotificationLog
from .srb_whatsapp_message_service import refresh_campaign_totals
from .srb_whatsapp import send_srb_notification


def send_srb_whatsapp_notification_task(log_id):
    log = SRBWhatsAppNotificationLog.objects.get(id=log_id)

    if log.status == SRBWhatsAppNotificationLog.STATUS_SKIPPED:
        return

    log.attempt_count += 1
    log.save(update_fields=["attempt_count"])
    try:
        result = send_srb_notification(log)
        if isinstance(result, dict):
            log.external_message_id = result.get("external_id", "")
            log.provider_response = result.get("response", {})
        else:
            log.external_message_id = result
            log.provider_response = {}
        log.status = SRBWhatsAppNotificationLog.STATUS_SENT
        log.error_message = ""
        log.sent_at = timezone.now()
        log.save(
            update_fields=[
                "external_message_id",
                "provider_response",
                "status",
                "error_message",
                "sent_at",
            ]
        )
    except Exception as exc:
        log.status = SRBWhatsAppNotificationLog.STATUS_FAILED
        log.error_message = str(exc)
        log.save(update_fields=["status", "error_message"])
        raise


def send_srb_whatsapp_campaign_recipient_task(recipient_id):
    recipient = SRBWhatsAppCampaignRecipient.objects.select_related("campaign").get(id=recipient_id)
    if recipient.status == SRBWhatsAppNotificationLog.STATUS_SKIPPED:
        refresh_campaign_totals(recipient.campaign)
        return

    recipient.attempt_count += 1
    recipient.save(update_fields=["attempt_count"])
    try:
        result = send_srb_notification(recipient)
        if isinstance(result, dict):
            recipient.external_message_id = result.get("external_id", "")
            recipient.provider_response = result.get("response", {})
        else:
            recipient.external_message_id = result
        recipient.status = SRBWhatsAppNotificationLog.STATUS_SENT
        recipient.error_message = ""
        recipient.sent_at = timezone.now()
        recipient.save(
            update_fields=[
                "external_message_id",
                "provider_response",
                "status",
                "error_message",
                "sent_at",
            ]
        )
    except Exception as exc:
        recipient.status = SRBWhatsAppNotificationLog.STATUS_FAILED
        recipient.error_message = str(exc)
        recipient.save(update_fields=["status", "error_message"])
    finally:
        refresh_campaign_totals(recipient.campaign)
