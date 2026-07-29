from django.conf import settings
from redis import Redis
from rq import Queue

from .models import SRBWhatsAppNotificationLog
from .tasks import (
    send_srb_whatsapp_campaign_recipient_task,
    send_srb_whatsapp_notification_task,
)


def get_srb_whatsapp_queue():
    redis_url = getattr(settings, "REDIS_URL", "redis://127.0.0.1:6379/0")
    return Queue(connection=Redis.from_url(redis_url))


def enqueue_notification_log(log):
    if log.status == SRBWhatsAppNotificationLog.STATUS_SKIPPED:
        return
    if getattr(settings, "SRB_WHATSAPP_SEND_SYNC", True):
        send_srb_whatsapp_notification_task(log.id)
    else:
        get_srb_whatsapp_queue().enqueue(send_srb_whatsapp_notification_task, log.id)


def enqueue_campaign(campaign):
    recipient_ids = campaign.recipients.filter(
        status=SRBWhatsAppNotificationLog.STATUS_QUEUED
    ).values_list("id", flat=True)
    if getattr(settings, "SRB_WHATSAPP_SEND_SYNC", True):
        for recipient_id in recipient_ids.iterator(chunk_size=100):
            send_srb_whatsapp_campaign_recipient_task(recipient_id)
    else:
        queue = get_srb_whatsapp_queue()
        for recipient_id in recipient_ids.iterator(chunk_size=100):
            queue.enqueue(send_srb_whatsapp_campaign_recipient_task, recipient_id)
