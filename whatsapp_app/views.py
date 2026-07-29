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
from django.conf import settings
from django.utils import timezone
from .forms import (
    SendBroadcastMessageForm,
    WhatsAppBusinessConfigForm,
    WhatsAppTemplateForm,
    SendTestMessageForm,
    WhatsAppCRMSettingsForm,
    WhatsAppCampaignForm,
)
from .models import (
    WhatsAppBusinessConfig,
    WhatsAppBusinessTemplate,
    WhatsAppBusinessMessageLog,
    WhatsAppCRMSettings,
    WhatsAppCampaign,
)
from .services import get_tenant_whatsapp_config, create_default_templates_for_tenant,create_template_in_cloud_api
from .tasks import send_whatsapp_message_task
from .crm import (
    ALL_CUSTOMERS_FILTER,
    CRM_CUSTOMER_FILTERS,
    build_customer_meta,
    crm_dashboard_stats,
    crm_filter_tabs,
    crm_segment_counts,
    customer_filter_map,
    get_crm_customers,
    inactive_customers_count,
    marketing_allowed_customers,
    notify_inactive_customers,
)
from main.models import Branch


def _current_branch(request):
    branch_id = request.session.get("branch_id") or request.session.get("branch")
    if branch_id is None:
        return None
    return Branch.objects.get(id=branch_id)


def _crm_settings(tenant):
    settings_obj, _ = WhatsAppCRMSettings.objects.get_or_create(tenant=tenant)
    return settings_obj


def _queue_or_send_message(tenant, to_phone, message_text):
    message_log = WhatsAppBusinessMessageLog.objects.create(
        tenant=tenant,
        to_phone=to_phone,
        template="text_message",
        body=message_text,
        variables={"body_params": [message_text]},
    )
    if getattr(settings, "WHATSAPP_APP_SEND_SYNC", True):
        try:
            send_whatsapp_message_task(tenant.schema_name, message_log.id)
        except Exception:
            pass
    else:
        queue = Queue(connection=Redis())
        queue.enqueue(send_whatsapp_message_task, tenant.schema_name, message_log.id)
    return message_log


def _send_campaign_messages(tenant, campaign):
    crm_settings = _crm_settings(tenant)
    if not crm_settings.allow_promotional_messages or not crm_settings.allow_marketing:
        campaign.status = WhatsAppCampaign.STATUS_FAILED
        campaign.error_message = _("Marketing messages are disabled in CRM settings.")
        campaign.save(update_fields=["status", "error_message"])
        return 0

    today_count = WhatsAppBusinessMessageLog.objects.filter(
        tenant=tenant,
        created_at__date=timezone.now().date(),
    ).count()
    remaining = max(crm_settings.max_messages_per_day - today_count, 0)
    customers_qs = get_crm_customers(campaign.branch_id, campaign.segment)
    if crm_settings.respect_opt_out:
        customers_qs = marketing_allowed_customers(customers_qs)
    customers = list(customers_qs[:remaining])

    for customer in customers:
        _queue_or_send_message(tenant, customer.phone, campaign.message)

    campaign.recipient_count = len(customers)
    campaign.status = WhatsAppCampaign.STATUS_SENT
    campaign.sent_at = timezone.now()
    campaign.error_message = ""
    campaign.save(update_fields=["recipient_count", "status", "sent_at", "error_message"])
    return len(customers)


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
def crm_dashboard_view(request):
    tenant = request.tenant
    branch = _current_branch(request)
    if branch is None:
        messages.error(request, _("Branch not selected."))
        return redirect("index")

    stats = crm_dashboard_stats(branch.id)
    return render(
        request,
        "whatsapp_app/crm_dashboard.html",
        {
            "stats": stats,
            "segment_counts": stats["counts"],
            "branch": branch,
            "config": get_tenant_whatsapp_config(tenant),
        },
    )


@login_required
def crm_segments_view(request):
    branch = _current_branch(request)
    if branch is None:
        messages.error(request, _("Branch not selected."))
        return redirect("index")

    counts = crm_segment_counts(branch.id)
    segments = crm_filter_tabs(counts)
    selected = request.GET.get("segment", ALL_CUSTOMERS_FILTER)
    if selected not in CRM_CUSTOMER_FILTERS:
        selected = ALL_CUSTOMERS_FILTER

    customers = get_crm_customers(branch.id, selected)[:100]
    return render(
        request,
        "whatsapp_app/crm_segments.html",
        {
            "segments": segments,
            "selected_segment": selected,
            "customers": customers,
        },
    )


@login_required
def campaign_list_view(request):
    branch = _current_branch(request)
    if branch is None:
        messages.error(request, _("Branch not selected."))
        return redirect("index")
    campaigns = WhatsAppCampaign.objects.filter(tenant=request.tenant, branch_id=branch.id)
    return render(request, "whatsapp_app/campaign_list.html", {"campaigns": campaigns})


@login_required
def campaign_create_view(request):
    tenant = request.tenant
    branch = _current_branch(request)
    if branch is None:
        messages.error(request, _("Branch not selected."))
        return redirect("index")

    if request.method == "POST":
        form = WhatsAppCampaignForm(request.POST)
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.tenant = tenant
            campaign.branch_id = branch.id
            campaign.status = (
                WhatsAppCampaign.STATUS_SCHEDULED
                if campaign.send_later
                else WhatsAppCampaign.STATUS_DRAFT
            )
            campaign.save()
            if campaign.send_later:
                messages.success(request, _("Campaign scheduled."))
            else:
                count = _send_campaign_messages(tenant, campaign)
                messages.success(request, _("Campaign sent to ") + str(count) + _(" customer(s)."))
            return redirect("whatsapp_app:campaign_list")
    else:
        initial = {}
        segment = request.GET.get("segment")
        if segment in CRM_CUSTOMER_FILTERS:
            initial["segment"] = segment
        form = WhatsAppCampaignForm(initial=initial)

    return render(request, "whatsapp_app/campaign_form.html", {"form": form})


@login_required
def crm_settings_view(request):
    crm_settings = _crm_settings(request.tenant)
    if request.method == "POST":
        form = WhatsAppCRMSettingsForm(request.POST, instance=crm_settings)
        if form.is_valid():
            form.save()
            messages.success(request, _("CRM settings saved."))
            return redirect("whatsapp_app:crm_settings")
    else:
        form = WhatsAppCRMSettingsForm(instance=crm_settings)

    config = get_tenant_whatsapp_config(request.tenant)
    templates = WhatsAppBusinessTemplate.objects.filter(tenant=request.tenant).order_by("name")
    return render(
        request,
        "whatsapp_app/crm_settings.html",
        {
            "form": form,
            "config": config,
            "templates": templates,
        },
    )



@login_required
def send_test_message_view(request):
    tenant = request.tenant
    config = get_tenant_whatsapp_config(tenant)

    branch_id = request.session.get("branch_id") or request.session.get("branch")

    if branch_id is None:
        messages.error(request, _("Branch not selected."))
        return redirect("index")

    branch = Branch.objects.get(id=branch_id)
    customer_filter = request.GET.get("customer_filter", ALL_CUSTOMERS_FILTER)
    if customer_filter not in CRM_CUSTOMER_FILTERS:
        customer_filter = ALL_CUSTOMERS_FILTER
    inactive_count = inactive_customers_count(branch_id)
    try:
        notify_inactive_customers(request, branch, inactive_count)
    except Exception:
        pass

    saved_templates = WhatsAppBusinessTemplate.objects.filter(tenant=tenant).order_by("-updated_at", "name")

    if request.method == "POST" and config is not None and config.is_active:
        form = SendBroadcastMessageForm(
            request.POST,
            branch_id=branch_id,
            tenant=tenant,
            customer_filter=customer_filter,
        )
        if form.is_valid():
            customers = form.cleaned_data["customers"]
            selected_template = form.cleaned_data.get("template")
            message_text = (form.cleaned_data["message"] or "").strip()
            if selected_template and not message_text:
                message_text = selected_template.body

            if form.cleaned_data.get("save_as_template"):
                template_name = form.cleaned_data["template_name"].strip()
                WhatsAppBusinessTemplate.objects.update_or_create(
                    tenant=tenant,
                    name=template_name,
                    language="ar",
                    defaults={
                        "category": "MARKETING",
                        "body": message_text,
                        "meta_status": "LOCAL",
                    },
                )

            template_name = "text_message"

            for customer in customers:
                to_phone = customer.phone

                message_log = WhatsAppBusinessMessageLog.objects.create(
                    tenant=tenant,
                    to_phone=to_phone,
                    template=template_name,
                    body=message_text,
                    variables={"body_params": [message_text]},
                )

                if getattr(settings, "WHATSAPP_APP_SEND_SYNC", True):
                    try:
                        send_whatsapp_message_task(tenant.schema_name, message_log.id)
                    except Exception:
                        pass
                else:
                    queue = Queue(connection=Redis())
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
    elif request.method == "POST":
        messages.error(request, _("WhatsApp Cloud API configuration is missing or inactive."))
        form = SendBroadcastMessageForm(
            request.POST,
            branch_id=branch_id,
            tenant=tenant,
            customer_filter=customer_filter,
        )

    else:
        form = SendBroadcastMessageForm(
            branch_id=branch_id,
            tenant=tenant,
            customer_filter=customer_filter,
        )

    segment_counts = crm_segment_counts(branch_id)
    customer_meta = build_customer_meta(form.fields["customers"].queryset)

    return render(
        request,
        "whatsapp_app/send_test_message.html",
        {
            "form": form,
            "config": config,
            "saved_templates": saved_templates,
            "customer_filter": customer_filter,
            "customer_filters": customer_filter_map(),
            "customer_filter_tabs": crm_filter_tabs(segment_counts),
            "segment_counts": segment_counts,
            "inactive_customers_count": inactive_count,
            "customer_meta": customer_meta,
        },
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
