import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django_tenants.utils import get_tenant_model
from django.utils.translation import ugettext as _

from redis import Redis
from rq import Queue
from .forms import SendBroadcastMessageForm, WhatsAppBusinessConfigForm, WhatsAppTemplateForm, SendTestMessageForm
from .models import WhatsAppBusinessConfig, WhatsAppBusinessTemplate, WhatsAppBusinessMessageLog
from .services import get_tenant_whatsapp_config, create_default_templates_for_tenant,create_template_in_cloud_api
from .tasks import send_whatsapp_message_task


@login_required
def whatsapp_config_view(request):
    tenant = request.tenant
    try:
        config = tenant.whatsapp_business_config
    except WhatsAppBusinessConfig.DoesNotExist:
        config = WhatsAppBusinessConfig(tenant=tenant)

    if request.method == "POST":
        form = WhatsAppBusinessConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.instance.tenant = tenant
            form.save()

            # Auto-create default templates (DB-side)
            create_default_templates_for_tenant(tenant)

            messages.success(request, _("WhatsApp Cloud API configuration saved."))
            return redirect("whatsapp_app:whatsapp_business_config")
    else:
        form = WhatsAppBusinessConfigForm(instance=config)

    return render(
        request,
        "whatsapp_app/config_form.html",
        {"form": form},
    )


@login_required
def template_list_view(request):
    tenant = request.tenant
    templates = WhatsAppBusinessTemplate.objects.filter(tenant=tenant).order_by("name")

    return render(
        request,
        "whatsapp_app/template_list.html",
        {"templates": templates},
    )

@login_required
def template_create_view(request):
    tenant = request.tenant
    config = get_tenant_whatsapp_config(tenant)

    config_missing = False
    if config is None or not config.is_active:
        config_missing = True

    if request.method == "POST" and not config_missing:
        form = WhatsAppTemplateForm(request.POST, tenant=tenant)
        if form.is_valid():
            tpl = form.save(commit=False)
            tpl.tenant = tenant
            tpl.meta_status = "PENDING"
            tpl.save()

            # Create template in Cloud API
            try:
                api_response = create_template_in_cloud_api(config, tpl)
                tpl.meta_id = api_response.get("id")
                tpl.meta_status = api_response.get("status", "PENDING")
                tpl.save(update_fields=["meta_id", "meta_status"])
                messages.success(request, _("Template created successfully in WhatsApp Cloud API."))
            except Exception as exc:
                messages.error(request, _("Template saved locally but failed to create in WhatsApp Cloud API: ") + str(exc))

            return redirect("whatsapp_app:template_list")
    else:
        form = WhatsAppTemplateForm(tenant=tenant)

    return render(
        request,
        "whatsapp_app/template_create.html",
        {
            "form": form,
            "config_missing": config_missing,
        },
    )



@login_required
def send_test_message_view(request):
    tenant = request.tenant
    config = get_tenant_whatsapp_config(tenant)

    if config is None or not config.is_active:
        messages.error(request, _("WhatsApp Cloud API configuration is missing or inactive."))
        return redirect("whatsapp_app:whatsapp_business_config")

    branch_id = request.session.get("branch_id")

    if branch_id is None:
        messages.error(request, _("Branch not selected."))
        return redirect("dashboard")  # or wherever you want

    if request.method == "POST":
        form = SendBroadcastMessageForm(request.POST, branch_id=branch_id)
        if form.is_valid():
            customers = form.cleaned_data["customers"]
            message_text = form.cleaned_data["message"]

            template_name = "text_message"

            queue = Queue(connection=Redis())

            for customer in customers:
                to_phone = customer.phone

                message_log = WhatsAppBusinessMessageLog.objects.create(
                    tenant=tenant,
                    to_phone=to_phone,
                    template=template_name,
                    body=message_text,
                    variables={"body_params": [message_text]},
                )

                queue.enqueue(
                    send_whatsapp_message_task,
                    tenant.schema_name,
                    message_log.id,
                )

            messages.success(
                request,
                _("Message queued for ") + str(len(customers)) + _(" customers")
            )
            return redirect("whatsapp_app:message_log_list")

    else:
        form = SendBroadcastMessageForm(branch_id=branch_id)

    return render(
        request,
        "whatsapp_app/send_test_message.html",
        {"form": form},
    )




@login_required
def message_log_list_view(request):
    tenant = request.tenant
    logs = WhatsAppBusinessMessageLog.objects.filter(tenant=tenant).filter(template="text_message").order_by("-created_at")[:100]

    return render(
        request,
        "whatsapp_app/message_log_list.html",
        {"logs": logs},
    )


@csrf_exempt
def whatsapp_webhook_view(request):
    # Verification (GET)
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        challenge = request.GET.get("hub.challenge")
        verify_token = request.GET.get("hub.verify_token")

        if mode == "subscribe" and challenge and verify_token:
            TenantModel = get_tenant_model()
            try:
                wa_config = WhatsAppBusinessConfig.objects.get(verify_token=verify_token)
            except WhatsAppBusinessConfig.DoesNotExist:
                return HttpResponse(status=403)

            return HttpResponse(challenge, status=200)

        return HttpResponse(status=403)

    # Webhook notifications (POST)
    if request.method == "POST":
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return HttpResponse(status=400)

        entries = payload.get("entry", [])
        for entry in entries:
            changes = entry.get("changes", [])
            for change in changes:
                value = change.get("value", {})
                statuses = value.get("statuses", [])
                messages = value.get("messages", [])

                # Update outbound message statuses
                for status_item in statuses:
                    wa_message_id = status_item.get("id")
                    status = status_item.get("status")  # sent, delivered, read, etc.

                    qs = WhatsAppBusinessMessageLog.objects.filter(wa_message_id=wa_message_id)
                    for msg in qs:
                        if status == "delivered":
                            msg.status = WhatsAppBusinessMessageLog.STATUS_DELIVERED
                        elif status == "read":
                            msg.status = WhatsAppBusinessMessageLog.STATUS_READ
                        elif status in ("failed", "undeliverable"):
                            msg.status = WhatsAppBusinessMessageLog.STATUS_FAILED
                        msg.save(update_fields=["status"])

                # You can also handle inbound messages (customers replying) here

        return JsonResponse({"status": "ok"}, status=200)

    return HttpResponse(status=405)
