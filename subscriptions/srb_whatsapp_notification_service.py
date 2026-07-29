from datetime import date, timedelta
from types import SimpleNamespace

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import SRBWhatsAppAutomation, SRBWhatsAppNotificationLog
from .srb_whatsapp import (
    collect_subscription_notification_targets,
    get_salon_notification_phone,
    get_srb_whatsapp_config,
)
from .srb_whatsapp_template_service import (
    build_subscription_context,
    render_srb_whatsapp_message,
)


EVENT_TO_LEGACY_TYPE = {
    SRBWhatsAppAutomation.EVENT_EXPIRING: SRBWhatsAppNotificationLog.TYPE_EXPIRING_SOON,
    SRBWhatsAppAutomation.EVENT_EXPIRED: SRBWhatsAppNotificationLog.TYPE_EXPIRED,
    SRBWhatsAppAutomation.EVENT_RENEWED: "renewed",
    SRBWhatsAppAutomation.EVENT_ACTIVATED: SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION,
    SRBWhatsAppAutomation.EVENT_DEACTIVATED: "deactivated",
    SRBWhatsAppAutomation.EVENT_PAYMENT_SUCCEEDED: "payment_succeeded",
    SRBWhatsAppAutomation.EVENT_PAYMENT_FAILED: "payment_failed",
}


def automation_target_ids(automation):
    if automation.audience_type == SRBWhatsAppAutomation.AUDIENCE_SELECTED_SALONS:
        return list(automation.target_salons.values_list("id", flat=True))
    return None


def target_matches_automation_date(target, automation, today=None):
    today = today or date.today()
    expiry_date = target.expiry_date
    if not expiry_date:
        return False
    if automation.event == SRBWhatsAppAutomation.EVENT_EXPIRING:
        return expiry_date == today + timedelta(days=automation.days_before)
    if automation.event == SRBWhatsAppAutomation.EVENT_EXPIRED:
        return expiry_date == today
    return False


def automation_dedupe_key(automation, target):
    subscription_id = getattr(getattr(target, "subscription", None), "id", None) or "none"
    expiry = target.expiry_date.isoformat() if target.expiry_date else "none"
    return (
        f"srb:auto:{automation.id}:subscription:{subscription_id}:"
        f"salon:{target.salon.id}:branch:{target.branch_id}:expiry:{expiry}:days:{automation.days_before}"
    )


def create_automation_logs(automation, user=None, today=None):
    today = today or date.today()
    config = get_srb_whatsapp_config()
    if not config or not config.is_active or not automation.is_active:
        return []
    if not automation.template.is_active or automation.template.is_deleted:
        return []

    notification_type = EVENT_TO_LEGACY_TYPE.get(automation.event, automation.event)
    targets = collect_subscription_notification_targets(
        notification_type,
        automation.days_before,
        automation_target_ids(automation),
        config.default_country_code,
    )
    logs = []
    for target in targets:
        if not target_matches_automation_date(target, automation, today):
            continue
        dedupe_key = automation_dedupe_key(automation, target)
        if SRBWhatsAppNotificationLog.objects.filter(dedupe_key=dedupe_key).exists():
            continue

        status = SRBWhatsAppNotificationLog.STATUS_QUEUED
        error_message = ""
        message_body = ""
        variables = {}
        if not target.phone:
            status = SRBWhatsAppNotificationLog.STATUS_SKIPPED
            error_message = "Salon WhatsApp number is missing or invalid."
        else:
            try:
                values = build_subscription_context(target, config)
                message_body, variables = render_srb_whatsapp_message(
                    automation.template.body,
                    values,
                )
            except Exception as exc:
                status = SRBWhatsAppNotificationLog.STATUS_SKIPPED
                error_message = str(exc)

        try:
            with transaction.atomic():
                log = SRBWhatsAppNotificationLog.objects.create(
                    salon=target.salon,
                    subscription=target.subscription,
                    branch_id=target.branch_id,
                    branch_name=target.branch_name,
                    notification_type=notification_type,
                    provider=config.provider,
                    to_phone=target.phone,
                    message_body=message_body,
                    template=automation.template,
                    automation=automation,
                    template_name=automation.template.name,
                    variables=variables,
                    status=status,
                    error_message=error_message,
                    is_automatic=True,
                    dedupe_key=dedupe_key,
                    created_by=user,
                )
        except IntegrityError:
            continue
        logs.append(log)
    return logs


def process_due_automations(enqueue_callback=None, today=None):
    today = today or date.today()
    results = {"automations": 0, "prepared": 0, "queued": 0, "skipped": 0}
    automations = (
        SRBWhatsAppAutomation.objects.select_related("template")
        .filter(is_active=True, auto_send=True, template__is_active=True, template__is_deleted=False)
        .order_by("id")
    )
    for automation in automations:
        if automation.send_date and automation.send_date != today:
            continue
        if automation.send_time and timezone.localtime().time() < automation.send_time:
            continue
        results["automations"] += 1
        try:
            logs = create_automation_logs(automation, today=today)
        except Exception:
            continue
        results["prepared"] += len(logs)
        for log in logs:
            if log.status == SRBWhatsAppNotificationLog.STATUS_SKIPPED:
                results["skipped"] += 1
                continue
            if enqueue_callback:
                try:
                    enqueue_callback(log)
                    results["queued"] += 1
                except Exception as exc:
                    log.status = SRBWhatsAppNotificationLog.STATUS_FAILED
                    log.error_message = str(exc)
                    log.save(update_fields=["status", "error_message"])
    return results


def create_event_automation_logs(
    event,
    salon,
    branch_id,
    branch_name,
    expiry_date,
    subscription=None,
    user=None,
):
    if salon is None:
        return []
    config = get_srb_whatsapp_config()
    if not config or not config.is_active:
        return []
    automations = SRBWhatsAppAutomation.objects.select_related("template").filter(
        event=event,
        is_active=True,
        auto_send=True,
        template__is_active=True,
        template__is_deleted=False,
    )
    logs = []
    for automation in automations:
        if (
            automation.audience_type == SRBWhatsAppAutomation.AUDIENCE_SELECTED_SALONS
            and not automation.target_salons.filter(id=salon.id).exists()
        ):
            continue
        phone = get_salon_notification_phone(salon, config.default_country_code)
        target = SimpleNamespace(
            salon=salon,
            branch_id=branch_id,
            branch_name=branch_name,
            expiry_date=expiry_date,
            subscription=subscription,
            phone=phone,
        )
        dedupe_key = (
            f"srb:event:{event}:automation:{automation.id}:subscription:"
            f"{getattr(subscription, 'id', 'none')}:branch:{branch_id}:expiry:{expiry_date}"
        )
        if SRBWhatsAppNotificationLog.objects.filter(dedupe_key=dedupe_key).exists():
            continue
        status = SRBWhatsAppNotificationLog.STATUS_QUEUED
        error_message = ""
        body = ""
        variables = {}
        if not phone:
            status = SRBWhatsAppNotificationLog.STATUS_SKIPPED
            error_message = "Salon WhatsApp number is missing or invalid."
        else:
            try:
                body, variables = render_srb_whatsapp_message(
                    automation.template.body,
                    build_subscription_context(target, config),
                )
            except Exception as exc:
                status = SRBWhatsAppNotificationLog.STATUS_SKIPPED
                error_message = str(exc)
        try:
            log = SRBWhatsAppNotificationLog.objects.create(
                salon=salon,
                subscription=subscription,
                branch_id=branch_id,
                branch_name=branch_name,
                notification_type=EVENT_TO_LEGACY_TYPE.get(event, event),
                provider=config.provider,
                to_phone=phone,
                message_body=body,
                template=automation.template,
                automation=automation,
                template_name=automation.template.name,
                variables=variables,
                status=status,
                error_message=error_message,
                is_automatic=True,
                dedupe_key=dedupe_key,
                created_by=user,
            )
        except IntegrityError:
            continue
        logs.append(log)
    return logs
