from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from django_tenants.utils import get_tenant
from django.utils.translation import ugettext as _
from .forms import TwilioWhatsAppConfigForm, BulkWhatsAppTextForm
from .models import TwilioWhatsAppConfig, WhatsAppTemplate
from .services import get_tenant_twilio_config, get_template_for_tenant, create_message_log
from .tasks import send_whatsapp_message_task

from redis import Redis 
from rq import Queue
from salon_twilio.tasks import send_whatsapp_message_task



@login_required
def twilio_config_view(request):
    tenant = request.tenant

    try:
        config = tenant.twilio_whatsapp_config
    except TwilioWhatsAppConfig.DoesNotExist:
        config = TwilioWhatsAppConfig(tenant=tenant)

    if request.method == "POST":
        form = TwilioWhatsAppConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.save()

            # -----------------------------------------
            # Auto-create required WhatsApp templates
            # -----------------------------------------
            from salon_twilio.models import WhatsAppTemplate

            tenant = request.tenant

            required_templates = [
                (WhatsAppTemplate.TEMPLATE_TYPE_TEXT, "text_message"),
                (WhatsAppTemplate.TEMPLATE_TYPE_PDF_INVOICE, "pdf_invoice_message"),
            ]

            for template_type, twilio_name in required_templates:
                WhatsAppTemplate.objects.get_or_create(
                    tenant=tenant,
                    template_type=template_type,
                    defaults={
                        "twilio_template_name": twilio_name,
                        "language_code": "ar",   # Arabic as requested
                    },
                )

            messages.success(request, _("Twilio WhatsApp configuration saved."))
            return redirect("salon_twilio:twilio_config")

    else:
        form = TwilioWhatsAppConfigForm(instance=config)

    return render(
        request,
        "salon_twilio/twilio_config.html",
        {"form": form},
    )


@login_required
def bulk_text_message_view(request):
    tenant = request.tenant  # always available in tenant apps

    config = get_tenant_twilio_config(tenant)

    # If Twilio is not configured, show the warning card
    if config is None:
        return render(
            request,
            "salon_twilio/bulk_text_message.html",
            {
                "twilio_not_configured": True,
            },
        )

    # Twilio is configured → show the form
    template = get_template_for_tenant(
        tenant, WhatsAppTemplate.TEMPLATE_TYPE_TEXT
    )

    if template is None:
        return render(
            request,
            "salon_twilio/bulk_text_message.html",
            {
                "twilio_not_configured": True,
            },
        )

    if request.method == "POST":
        form = BulkWhatsAppTextForm(request.POST, tenant=tenant)
        if form.is_valid():
            customers = form.cleaned_data["customers"]
            message_body = form.cleaned_data["message_body"]

            for customer in customers:
                message_log = create_message_log(
                    tenant=tenant,
                    to_phone_number=customer.phone,
                    template=template,
                    body=message_body,
                    media_url="",
                    customer=customer,
                    order=None,
                )
                queue = Queue(connection=Redis())
                queue.enqueue(send_whatsapp_message_task, tenant.schema_name, message_log.id)



            messages.success(
                request,
                _("WhatsApp messages are being sent")
            )
            return redirect("salon_twilio:bulk_text_message")
    else:
        form = BulkWhatsAppTextForm(tenant=tenant)

    return render(
        request,
        "salon_twilio/bulk_text_message.html",
        {
            "form": form,
            "twilio_not_configured": False,
        },
    )

