from datetime import date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from tenants.models import Salon

from .forms import (
    SRBWhatsAppAutomationForm,
    SRBWhatsAppCampaignForm,
    SRBWhatsAppConfigForm,
    SRBWhatsAppLogFilterForm,
    SRBWhatsAppTemplateCategoryForm,
    SRBWhatsAppTemplateForm,
    SRBWhatsAppTestSendForm,
)
from .models import (
    SRBWhatsAppAutomation,
    SRBWhatsAppCampaign,
    SRBWhatsAppCampaignRecipient,
    SRBWhatsAppConfig,
    SRBWhatsAppNotificationLog,
    SRBWhatsAppTemplate,
    SRBWhatsAppTemplateCategory,
)
from .srb_whatsapp import (
    get_salon_notification_phone,
    get_srb_whatsapp_config,
    normalize_whatsapp_phone,
)
from .srb_whatsapp_errors import SRBWhatsAppError
from .srb_whatsapp_message_service import create_manual_campaign
from .srb_whatsapp_notification_service import create_automation_logs
from .srb_whatsapp_permissions import (
    PERMISSION_ACCESS,
    PERMISSION_AUTOMATION_CHANGE,
    PERMISSION_AUTOMATION_CREATE,
    PERMISSION_AUTOMATION_TEST,
    PERMISSION_AUTOMATION_TOGGLE,
    PERMISSION_BULK_SEND,
    PERMISSION_LOGS_MESSAGES,
    PERMISSION_LOGS_NOTIFICATIONS,
    PERMISSION_MANUAL_SEND,
    PERMISSION_SETTINGS,
    PERMISSION_TEMPLATE_CHANGE,
    PERMISSION_TEMPLATE_CREATE,
    srb_whatsapp_permission_required,
)
from .srb_whatsapp_template_service import (
    VARIABLE_DEFINITIONS,
    build_salon_context,
    render_srb_whatsapp_message,
)
from .srb_whatsapp_queue import enqueue_campaign, enqueue_notification_log


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_ACCESS)
def dashboard(request):
    context = {
        "active_automations": SRBWhatsAppAutomation.objects.filter(
            is_active=True, auto_send=True
        ).count(),
        "queued_notifications": SRBWhatsAppNotificationLog.objects.filter(
            status=SRBWhatsAppNotificationLog.STATUS_QUEUED
        ).count(),
        "failed_notifications": SRBWhatsAppNotificationLog.objects.filter(
            status=SRBWhatsAppNotificationLog.STATUS_FAILED
        ).count(),
        "recent_campaigns": SRBWhatsAppCampaign.objects.select_related("template")[:5],
        "recent_logs": SRBWhatsAppNotificationLog.objects.select_related(
            "salon", "automation"
        ).order_by("-created_at")[:8],
    }
    return render(request, "subscriptions/srb_whatsapp/dashboard.html", context)


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_SETTINGS)
def config(request):
    instance = SRBWhatsAppConfig.objects.order_by("-updated_at").first() or SRBWhatsAppConfig()
    form = SRBWhatsAppConfigForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Cartat API connected successfully."))
        return redirect("srb_whatsapp_config")
    return render(
        request,
        "subscriptions/srb_whatsapp/config.html",
        {
            "form": form,
            "api_connected": bool(instance.pk and instance.cartat_access_token),
        },
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_ACCESS)
def templates_list(request):
    template_kind = request.GET.get("kind", SRBWhatsAppTemplate.USAGE_MANUAL)
    if template_kind not in {
        SRBWhatsAppTemplate.USAGE_AUTOMATION,
        SRBWhatsAppTemplate.USAGE_MANUAL,
    }:
        template_kind = SRBWhatsAppTemplate.USAGE_MANUAL
    queryset = SRBWhatsAppTemplate.objects.select_related("category").filter(is_deleted=False)
    queryset = queryset.filter(usage_type=template_kind)
    query = (request.GET.get("q") or "").strip()
    if query:
        queryset = queryset.filter(Q(name__icontains=query) | Q(body__icontains=query))
    page = Paginator(queryset.order_by("category__sort_order", "name"), 20).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "subscriptions/srb_whatsapp/template_manage.html",
        {
            "templates": page.object_list,
            "page_obj": page,
            "query": query,
            "template_kind": template_kind,
        },
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_TEMPLATE_CREATE)
def template_create(request):
    template_kind = request.GET.get("kind", SRBWhatsAppTemplate.USAGE_MANUAL)
    if template_kind not in {
        SRBWhatsAppTemplate.USAGE_AUTOMATION,
        SRBWhatsAppTemplate.USAGE_MANUAL,
    }:
        template_kind = SRBWhatsAppTemplate.USAGE_MANUAL
    return _template_form(request, template_kind=template_kind)


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_TEMPLATE_CHANGE)
def template_edit(request, pk):
    instance = get_object_or_404(SRBWhatsAppTemplate, pk=pk, is_deleted=False)
    return _template_form(request, instance, template_kind=instance.usage_type)


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_TEMPLATE_CHANGE)
def template_archive(request, pk):
    template = get_object_or_404(SRBWhatsAppTemplate, pk=pk, is_deleted=False)
    if request.method == "POST":
        template.is_deleted = True
        template.is_active = False
        template.updated_by = request.user
        template.save(update_fields=["is_deleted", "is_active", "updated_by", "updated_at"])
        template.automations.update(is_active=False, auto_send=False)
        messages.success(request, _("Template archived without deleting its historical logs."))
    return redirect("srb_whatsapp_templates")


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_TEMPLATE_CHANGE)
def template_categories(request):
    edit_id = request.GET.get("edit")
    instance = None
    if edit_id and edit_id.isdigit():
        instance = get_object_or_404(SRBWhatsAppTemplateCategory, pk=int(edit_id))
    form = SRBWhatsAppTemplateCategoryForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Template category saved."))
        return redirect("srb_whatsapp_template_categories")
    return render(
        request,
        "subscriptions/srb_whatsapp/template_categories.html",
        {
            "form": form,
            "categories": SRBWhatsAppTemplateCategory.objects.order_by("sort_order", "name"),
            "editing": instance,
        },
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_TEMPLATE_CHANGE)
def template_category_toggle(request, pk):
    category = get_object_or_404(SRBWhatsAppTemplateCategory, pk=pk)
    if request.method == "POST":
        category.is_active = not category.is_active
        category.save(update_fields=["is_active", "updated_at"])
    return redirect("srb_whatsapp_template_categories")


def _template_form(request, instance=None, template_kind=SRBWhatsAppTemplate.USAGE_MANUAL):
    form = SRBWhatsAppTemplateForm(request.POST or None, instance=instance)
    form.fields["usage_type"].initial = template_kind
    form.fields["usage_type"].widget = form.fields["usage_type"].hidden_widget()
    if request.method == "POST" and form.is_valid():
        template = form.save(commit=False)
        if not template.pk:
            template.created_by = request.user
        template.updated_by = request.user
        template.save()
        messages.success(request, _("WhatsApp template saved."))
        return redirect(reverse("srb_whatsapp_templates") + "?kind=" + template.usage_type)
    return render(
        request,
        "subscriptions/srb_whatsapp/template_editor.html",
        {
            "form": form,
            "template": instance,
            "template_kind": template_kind,
            "available_variables": VARIABLE_DEFINITIONS,
        },
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_AUTOMATION_CREATE)
def automation_create(request):
    return _automation_form(request)


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_AUTOMATION_CHANGE)
def automation_edit(request, pk):
    return _automation_form(request, get_object_or_404(SRBWhatsAppAutomation, pk=pk))


def _automation_form(request, instance=None):
    form = SRBWhatsAppAutomationForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        automation = form.save(commit=False)
        if not automation.pk:
            automation.created_by = request.user
        automation.updated_by = request.user
        automation.save()
        form.save_m2m()
        messages.success(request, _("Automatic notification saved."))
        return redirect("srb_whatsapp_automations")
    return render(
        request,
        "subscriptions/srb_whatsapp/automation_form.html",
        {"form": form, "automation": instance},
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_ACCESS)
def automations_list(request):
    page = Paginator(
        SRBWhatsAppAutomation.objects.select_related("template").order_by(
            "event", "-days_before", "name"
        ),
        20,
    ).get_page(request.GET.get("page"))
    return render(
        request,
        "subscriptions/srb_whatsapp/automations.html",
        {"automations": page.object_list, "page_obj": page},
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_AUTOMATION_TOGGLE)
def automation_toggle(request, pk):
    if request.method != "POST":
        return redirect("srb_whatsapp_automations")
    automation = get_object_or_404(SRBWhatsAppAutomation, pk=pk)
    automation.is_active = not automation.is_active
    automation.updated_by = request.user
    automation.save(update_fields=["is_active", "updated_by", "updated_at"])
    messages.success(request, _("Automatic notification status updated."))
    return redirect("srb_whatsapp_automations")


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_AUTOMATION_TEST)
def automation_test(request, pk):
    automation = get_object_or_404(
        SRBWhatsAppAutomation.objects.select_related("template"), pk=pk
    )
    form = SRBWhatsAppTestSendForm(
        request.POST or None,
        initial={"message_body": automation.template.body},
    )
    preview = ""
    if request.method == "POST" and form.is_valid():
        config_obj = get_srb_whatsapp_config()
        salon = Salon.objects.exclude(schema_name="public").order_by("id").first()
        if not config_obj or not config_obj.is_active or not salon:
            messages.error(request, _("SRB WhatsApp configuration or sample salon is unavailable."))
        else:
            try:
                values = build_salon_context(
                    salon,
                    config_obj,
                    {
                        "salon_name": form.cleaned_data["sample_salon_name"],
                        "branch_name": "Test Branch",
                        "expiry_date": date.today(),
                        "remaining_days": automation.days_before,
                    },
                )
                preview, variables = render_srb_whatsapp_message(
                    form.cleaned_data["message_body"], values
                )
                phone = normalize_whatsapp_phone(
                    form.cleaned_data["phone"], config_obj.default_country_code
                )
                if not phone:
                    raise SRBWhatsAppError("Invalid WhatsApp number.")
                log = SRBWhatsAppNotificationLog.objects.create(
                    salon=salon,
                    notification_type=automation.event,
                    provider=config_obj.provider,
                    to_phone=phone,
                    message_body=preview,
                    template=automation.template,
                    automation=automation,
                    template_name=automation.template.name,
                    variables=variables,
                    is_test=True,
                    created_by=request.user,
                )
                enqueue_notification_log(log)
                messages.success(request, _("Test WhatsApp message processed."))
                return HttpResponseRedirect(
                    reverse("srb_whatsapp_notification_logs") + "?test=1"
                )
            except SRBWhatsAppError as exc:
                messages.error(request, str(exc))
    return render(
        request,
        "subscriptions/srb_whatsapp/automation_test.html",
        {
            "automation": automation,
            "form": form,
            "preview": preview,
            "available_variables": VARIABLE_DEFINITIONS,
        },
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_MANUAL_SEND)
def manual_send(request):
    form = SRBWhatsAppCampaignForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            if len(form.cleaned_data["salon_ids"]) > 1 and not user_can_bulk_send(request):
                raise SRBWhatsAppError("You do not have permission to send bulk messages.")
            campaign = create_manual_campaign(
                name=form.cleaned_data["name"],
                message_type=form.cleaned_data["message_type"],
                message_body=form.cleaned_data["message_body"],
                user=request.user,
                salon_ids=form.cleaned_data["salon_ids"],
                template=form.cleaned_data.get("template"),
                audience_type=(
                    "all_salons" if form.cleaned_data.get("all_salons") else "selected_salons"
                ),
            )
            transaction.on_commit(lambda: enqueue_campaign(campaign))
            messages.success(
                request,
                _("WhatsApp campaign prepared for %(count)s recipients.")
                % {"count": campaign.recipient_count},
            )
            return redirect("srb_whatsapp_campaign_detail", pk=campaign.pk)
        except SRBWhatsAppError as exc:
            messages.error(request, str(exc))
    return render(
        request,
        "subscriptions/srb_whatsapp/manual_send.html",
        {
            "form": form,
            "available_variables": VARIABLE_DEFINITIONS,
            "template_body_map": {
                str(item.pk): item.body for item in form.fields["template"].queryset
            },
        },
    )


def user_can_bulk_send(request):
    from .srb_whatsapp_permissions import user_has_srb_whatsapp_permission

    return user_has_srb_whatsapp_permission(request.user, PERMISSION_BULK_SEND)


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_MANUAL_SEND)
def salon_search(request):
    query = (request.GET.get("q") or "").strip()
    page_number = max(1, int(request.GET.get("page") or 1))
    queryset = Salon.objects.exclude(schema_name="public").select_related("owner")
    all_count = queryset.count()
    if query:
        queryset = queryset.filter(
            Q(name__icontains=query)
            | Q(phone__icontains=query)
            | Q(owner__phone__icontains=query)
        )
    paginator = Paginator(queryset.order_by("name"), 20)
    page = paginator.get_page(page_number)
    config_obj = get_srb_whatsapp_config()
    country_code = config_obj.default_country_code if config_obj else "966"
    return JsonResponse(
        {
            "results": [
                {
                    "id": salon.id,
                    "name": salon.name,
                    "phone": get_salon_notification_phone(salon, country_code),
                }
                for salon in page.object_list
            ],
            "has_next": page.has_next(),
            "total_count": all_count,
        }
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_LOGS_NOTIFICATIONS)
def notification_logs(request):
    form = SRBWhatsAppLogFilterForm(request.GET or None)
    queryset = SRBWhatsAppNotificationLog.objects.select_related(
        "salon", "subscription", "created_by", "template", "automation"
    ).filter(campaign__isnull=True)
    if request.GET.get("test") == "1":
        queryset = queryset.filter(is_test=True)
    if form.is_valid():
        data = form.cleaned_data
        if data.get("salon"):
            queryset = queryset.filter(salon__name__icontains=data["salon"])
        if data.get("phone"):
            queryset = queryset.filter(to_phone__icontains=data["phone"])
        if data.get("notification_type"):
            queryset = queryset.filter(notification_type__icontains=data["notification_type"])
        if data.get("status"):
            queryset = queryset.filter(status=data["status"])
        if data.get("date_from"):
            queryset = queryset.filter(created_at__date__gte=data["date_from"])
        if data.get("date_to"):
            queryset = queryset.filter(created_at__date__lte=data["date_to"])
    page = Paginator(queryset.order_by("-created_at"), 30).get_page(request.GET.get("page"))
    return render(
        request,
        "subscriptions/srb_whatsapp/notification_logs.html",
        {"logs": page.object_list, "page_obj": page, "filter_form": form},
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_LOGS_MESSAGES)
def campaigns_list(request):
    page = Paginator(
        SRBWhatsAppCampaign.objects.select_related("template", "created_by").order_by(
            "-created_at"
        ),
        20,
    ).get_page(request.GET.get("page"))
    return render(
        request,
        "subscriptions/srb_whatsapp/campaigns.html",
        {"campaigns": page.object_list, "page_obj": page},
    )


@login_required(login_url="/members/login_user/")
@srb_whatsapp_permission_required(PERMISSION_LOGS_MESSAGES)
def campaign_detail(request, pk):
    campaign = get_object_or_404(
        SRBWhatsAppCampaign.objects.select_related("template", "created_by"), pk=pk
    )
    recipients = campaign.recipients.select_related("salon").order_by("id")
    status = request.GET.get("status")
    if status:
        recipients = recipients.filter(status=status)
    page = Paginator(recipients, 30).get_page(request.GET.get("page"))
    return render(
        request,
        "subscriptions/srb_whatsapp/campaign_detail.html",
        {"campaign": campaign, "recipients": page.object_list, "page_obj": page},
    )
