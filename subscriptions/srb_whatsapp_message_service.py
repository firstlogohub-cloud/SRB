from django.db import transaction
from django.utils import timezone

from tenants.models import Salon

from .models import (
    SRBWhatsAppCampaign,
    SRBWhatsAppCampaignRecipient,
    SRBWhatsAppNotificationLog,
)
from .srb_whatsapp import get_salon_notification_phone, get_srb_whatsapp_config
from .srb_whatsapp_errors import SRBWhatsAppError
from .srb_whatsapp_template_service import (
    build_salon_context,
    render_srb_whatsapp_message,
)


def eligible_salons_queryset(salon_ids=None):
    queryset = Salon.objects.exclude(schema_name="public").select_related("owner").order_by("name")
    if salon_ids is not None:
        queryset = queryset.filter(id__in=salon_ids)
    return queryset


@transaction.atomic
def create_manual_campaign(
    name,
    message_type,
    message_body,
    user,
    salon_ids,
    template=None,
    audience_type="selected_salons",
):
    config = get_srb_whatsapp_config()
    if not config or not config.is_active:
        raise SRBWhatsAppError("SRB WhatsApp configuration is missing or inactive.")
    if not message_body or not message_body.strip():
        raise SRBWhatsAppError("Message body is required.")

    salon_ids = list(dict.fromkeys(int(value) for value in salon_ids))
    if not salon_ids:
        raise SRBWhatsAppError("Select at least one salon.")

    campaign = SRBWhatsAppCampaign.objects.create(
        name=name,
        message_type=message_type,
        template=template,
        message_body=message_body,
        audience_type=audience_type,
        recipient_count=len(salon_ids),
        status=SRBWhatsAppCampaign.STATUS_QUEUED,
        created_by=user,
        started_at=timezone.now(),
    )

    recipients = []
    found_ids = set()
    for salon in eligible_salons_queryset(salon_ids).iterator(chunk_size=100):
        found_ids.add(salon.id)
        phone = get_salon_notification_phone(salon, config.default_country_code)
        status = SRBWhatsAppNotificationLog.STATUS_QUEUED
        error_message = ""
        final_message = ""
        if not phone:
            status = SRBWhatsAppNotificationLog.STATUS_SKIPPED
            error_message = "Salon WhatsApp number is missing or invalid."
        else:
            try:
                final_message, _variables = render_srb_whatsapp_message(
                    message_body,
                    build_salon_context(salon, config),
                )
            except Exception as exc:
                status = SRBWhatsAppNotificationLog.STATUS_SKIPPED
                error_message = str(exc)
        recipients.append(
            SRBWhatsAppCampaignRecipient(
                campaign=campaign,
                salon=salon,
                recipient_name=salon.name,
                phone=phone,
                message_body=final_message,
                provider=config.provider,
                status=status,
                error_message=error_message,
            )
        )

    missing_ids = set(salon_ids) - found_ids
    if missing_ids:
        raise SRBWhatsAppError("One or more selected salons no longer exist.")

    SRBWhatsAppCampaignRecipient.objects.bulk_create(recipients, batch_size=200)
    campaign.skipped_count = sum(
        1 for recipient in recipients if recipient.status == SRBWhatsAppNotificationLog.STATUS_SKIPPED
    )
    campaign.save(update_fields=["skipped_count"])
    return campaign


def refresh_campaign_totals(campaign):
    recipients = campaign.recipients.all()
    campaign.sent_count = recipients.filter(status=SRBWhatsAppNotificationLog.STATUS_SENT).count()
    campaign.failed_count = recipients.filter(status=SRBWhatsAppNotificationLog.STATUS_FAILED).count()
    campaign.skipped_count = recipients.filter(status=SRBWhatsAppNotificationLog.STATUS_SKIPPED).count()
    pending = recipients.filter(status=SRBWhatsAppNotificationLog.STATUS_QUEUED).exists()
    if pending:
        campaign.status = SRBWhatsAppCampaign.STATUS_PROCESSING
    elif campaign.failed_count or campaign.skipped_count:
        campaign.status = (
            SRBWhatsAppCampaign.STATUS_PARTIAL
            if campaign.sent_count
            else SRBWhatsAppCampaign.STATUS_FAILED
        )
        campaign.completed_at = timezone.now()
    else:
        campaign.status = SRBWhatsAppCampaign.STATUS_COMPLETED
        campaign.completed_at = timezone.now()
    campaign.save(
        update_fields=[
            "sent_count",
            "failed_count",
            "skipped_count",
            "status",
            "completed_at",
        ]
    )
    return campaign
