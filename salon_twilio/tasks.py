from django.conf import settings
from django.template.loader import render_to_string
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from django_tenants.utils import schema_context

from xhtml2pdf import pisa
from io import BytesIO
from redis import Redis
from rq import Queue, get_current_job

from .models import WhatsAppMessageLog
from .services import (
    get_tenant_twilio_config,
    build_twilio_client,
)
from main.models import Customer, Order



def send_whatsapp_message_task(tenant_schema_name, message_log_id):
    """
    Send a WhatsApp message using the data in WhatsAppMessageLog.
    Runs inside the tenant schema.
    """
    from django_tenants.utils import get_tenant_model

    TenantModel = get_tenant_model()

    with schema_context(tenant_schema_name):
        message_log = WhatsAppMessageLog.objects.select_related(
            "tenant", "template"
        ).get(id=message_log_id)

        tenant = message_log.tenant
        config = get_tenant_twilio_config(tenant)

        if config is None:
            message_log.status = WhatsAppMessageLog.STATUS_FAILED
            message_log.error_message = "Twilio configuration missing or inactive."
            message_log.save(update_fields=["status", "error_message"])
            return

        client = build_twilio_client(config)

        from_number = f"whatsapp:{config.from_whatsapp_number}"
        to_number = f"whatsapp:{message_log.to_phone_number}"

        try:
            kwargs = {
                "from_": from_number,
                "to": to_number,
                "body": message_log.body,
            }

            if message_log.media_url:
                kwargs["media_url"] = [message_log.media_url]

            twilio_message = client.messages.create(**kwargs)

            message_log.twilio_sid = twilio_message.sid
            message_log.from_phone_number = config.from_whatsapp_number
            message_log.status = WhatsAppMessageLog.STATUS_SENT
            message_log.error_message = ""
            message_log.save(
                update_fields=[
                    "twilio_sid",
                    "from_phone_number",
                    "status",
                    "error_message",
                ]
            )

        except Exception as exc:
            message_log.status = WhatsAppMessageLog.STATUS_FAILED
            message_log.error_message = str(exc)
            message_log.save(update_fields=["status", "error_message"])

            # Optional: simple retry logic (RQ-style)
            job = get_current_job()
            if job.meta.get("retries", 0) < 3:
                job.meta["retries"] = job.meta.get("retries", 0) + 1
                job.save_meta()

                q = Queue(connection=Redis())
                q.enqueue_in(
                    10,  # retry after 10 seconds
                    send_whatsapp_message_task,
                    tenant_schema_name,
                    message_log_id,
                )
            else:
                raise



def generate_invoice_pdf_and_send_task(tenant_schema_name, order_id):
    """
    Generate PDF for an order invoice using xhtml2pdf,
    upload it, and send via WhatsApp.
    """
    from django_tenants.utils import get_tenant_model
    from .models import WhatsAppTemplate
    from .services import get_template_for_tenant, create_message_log

    TenantModel = get_tenant_model()

    with schema_context(tenant_schema_name):
        order = Order.objects.select_related("customer").get(id=order_id)
        customer = order.customer
        tenant = TenantModel.objects.get(schema_name=tenant_schema_name)

        template = get_template_for_tenant(
            tenant,
            WhatsAppTemplate.TEMPLATE_TYPE_PDF_INVOICE,
        )

        if template is None:
            return

        # Render invoice HTML
        html_content = render_to_string(
            "orders/invoice.html",
            {"order": order, "customer": customer, "tenant": tenant},
        )

        # Convert HTML → PDF
        pdf_buffer = BytesIO()
        pisa_status = pisa.CreatePDF(html_content, dest=pdf_buffer)
        pdf_bytes = pdf_buffer.getvalue()

        # Save PDF
        filename = (
            f"invoices/{tenant_schema_name}/order_{order.id}_"
            f"{timezone.now().strftime('%Y%m%d%H%M%S')}.pdf"
        )
        path = default_storage.save(filename, ContentFile(pdf_bytes))

        media_url = f"{settings.FRONTEND_BASE_URL}{default_storage.url(path)}"

        # Create message log
        message_log = create_message_log(
            tenant=tenant,
            to_phone_number=customer.phone_number,
            template=template,
            body="",
            media_url=media_url,
            customer=customer,
            order=order,
        )

        # Queue WhatsApp sending
        queue = Queue(connection=Redis())
        queue.enqueue(send_whatsapp_message_task, tenant.schema_name, message_log.id)


