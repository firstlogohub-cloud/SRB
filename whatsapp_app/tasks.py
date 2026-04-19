from redis import Redis
from rq import Queue, get_current_job
from django_tenants.utils import schema_context, get_tenant_model

from .models import WhatsAppBusinessMessageLog
from .services import get_tenant_whatsapp_config, send_template_message
from datetime import timedelta

def send_whatsapp_message_task(tenant_schema_name: str, message_log_id: int):
    TenantModel = get_tenant_model()

    with schema_context(tenant_schema_name):
        tenant = TenantModel.objects.get(schema_name=tenant_schema_name)
        config = get_tenant_whatsapp_config(tenant)

        message_log = WhatsAppBusinessMessageLog.objects.select_related("tenant").get(
            id=message_log_id
        )

        if config is None or not config.is_active:
            message_log.status = WhatsAppBusinessMessageLog.STATUS_FAILED
            message_log.error_message = "WhatsApp Cloud API configuration missing or inactive."
            message_log.save(update_fields=["status", "error_message"])
            return

        if message_log.template is None:
            message_log.status = WhatsAppBusinessMessageLog.STATUS_FAILED
            message_log.error_message = "No template linked to this message."
            message_log.save(update_fields=["status", "error_message"])
            return

        try:
            variables = message_log.variables.get("body_params", [])
            api_response = send_template_message(
                config=config,
                to_phone=message_log.to_phone,
                template=message_log.template,
                variables=variables,
            )

            wa_message_id = api_response.get("messages", [{}])[0].get("id")

            message_log.wa_message_id = wa_message_id
            message_log.status = WhatsAppBusinessMessageLog.STATUS_SENT
            message_log.error_message = ""
            message_log.save(update_fields=["wa_message_id", "status", "error_message"])

        except Exception as exc:
            message_log.status = WhatsAppBusinessMessageLog.STATUS_FAILED
            message_log.error_message = str(exc)
            message_log.save(update_fields=["status", "error_message"])

            job = get_current_job()
            if job and job.meta.get("retries", 0) < 2:
                job.meta["retries"] = job.meta.get("retries", 0) + 1
                job.save_meta()
                q = Queue(connection=Redis())
                q.enqueue_in(
                    timedelta(seconds=10),
                    send_whatsapp_message_task,
                    tenant_schema_name,
                    message_log_id,
                )
            else:
                raise
