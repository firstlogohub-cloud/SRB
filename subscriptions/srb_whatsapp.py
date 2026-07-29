import re
from dataclasses import dataclass
from datetime import date, timedelta

import requests
from django.conf import settings
from django.db import connection
from django.utils import timezone
from django_tenants.utils import get_tenant_model, schema_context

from main.models import Branch
from tenants.models import Salon
from .models import SRBWhatsAppConfig, SRBWhatsAppNotificationLog, SRBWhatsAppTemplate, Subscription
from .srb_whatsapp_errors import SRBWhatsAppError
from .srb_whatsapp_template_service import (
    build_salon_context,
    build_subscription_context,
    render_srb_whatsapp_message,
)


@dataclass
class SubscriptionNotificationTarget:
    salon: Salon
    branch_id: int
    branch_name: str
    expiry_date: object
    subscription: Subscription
    phone: str


def get_srb_whatsapp_config():
    config = SRBWhatsAppConfig.objects.order_by("-updated_at").first()
    if config is not None:
        return config

    cartat_token = getattr(settings, "CARTAT_ACCESS_TOKEN", "")
    if cartat_token:
        return SRBWhatsAppConfig(
            provider=SRBWhatsAppConfig.PROVIDER_CARTAT,
            cartat_access_token=cartat_token,
            cartat_text_endpoint=getattr(settings, "CARTAT_TEXT_ENDPOINT", "https://api.cartat.net/message/text"),
            default_country_code=getattr(settings, "WHATSAPP_OTP_DEFAULT_COUNTRY_CODE", "966"),
            support_phone=getattr(settings, "SUPPORT_WHATSAPP_NUMBER", ""),
            is_active=True,
        )

    return None


def normalize_whatsapp_phone(phone, default_country_code="966"):
    digits = re.sub(r"\D+", "", phone or "")
    if not digits:
        return ""

    if digits.startswith("00"):
        digits = digits[2:]

    default_country_code = (default_country_code or "966").lstrip("+")
    if digits.startswith("0") and default_country_code:
        digits = default_country_code + digits[1:]
    elif len(digits) == 9 and default_country_code:
        digits = default_country_code + digits

    if len(digits) < 8 or len(digits) > 15:
        return ""
    return f"+{digits}"


def format_twilio_whatsapp_phone(phone, default_country_code="966"):
    normalized = normalize_whatsapp_phone(phone, default_country_code)
    if not normalized:
        return ""
    return f"whatsapp:{normalized}"


def get_salon_notification_phone(salon, default_country_code="966"):
    owner_phone = getattr(getattr(salon, "owner", None), "phone", "") or ""
    phone = owner_phone or salon.phone
    return normalize_whatsapp_phone(phone, default_country_code)


def render_subscription_message(template, target, config):
    return render_srb_whatsapp_message(
        template,
        build_subscription_context(target, config),
    )[0]


def render_subscription_message_from_values(template, salon, branch_name, expiry_date, config):
    values = build_salon_context(
        salon,
        config,
        {"branch_name": branch_name, "expiry_date": expiry_date},
    )
    return render_srb_whatsapp_message(template, values)[0]


def get_active_srb_template(notification_type, require_auto=False):
    templates = SRBWhatsAppTemplate.objects.filter(
        notification_type=notification_type,
        is_active=True,
    ).order_by("-updated_at")
    if require_auto:
        templates = templates.filter(auto_send=True)
    return templates.first()


def get_subscription_for_branch(salon, branch_id):
    with schema_context("public"):
        return (
            Subscription.objects.filter(salon_id=salon.id, branch_id=branch_id)
            .order_by("-date_to", "-created_at")
            .first()
        )


def collect_subscription_notification_targets(notification_type, days_before=3, salon_ids=None, default_country_code="966"):
    today = date.today()
    end_date = today + timedelta(days=days_before or 0)
    salon_ids = set(salon_ids or [])
    tenant_model = get_tenant_model()
    targets = []

    subscription_types = {
        SRBWhatsAppNotificationLog.TYPE_EXPIRED,
        SRBWhatsAppNotificationLog.TYPE_EXPIRING_SOON,
    }

    # Manual and custom messages address selected SRB customers directly and
    # do not require a branch or subscription record.
    if notification_type not in subscription_types:
        if not salon_ids:
            return targets
        for tenant in tenant_model.objects.filter(id__in=salon_ids).exclude(schema_name="public"):
            targets.append(
                SubscriptionNotificationTarget(
                    salon=tenant,
                    branch_id=None,
                    branch_name="",
                    expiry_date="",
                    subscription=None,
                    phone=get_salon_notification_phone(tenant, default_country_code),
                )
            )
        return targets

    for tenant in tenant_model.objects.exclude(schema_name="public"):
        # The submitted IDs identify tenants in the public registry. Filtering
        # Branch.salon inside each schema can match stale/colliding IDs.
        if salon_ids and tenant.id not in salon_ids:
            continue

        with schema_context(tenant.schema_name):
            if "main_branch" not in connection.introspection.table_names():
                continue

            branches = Branch.objects.select_related("salon").filter(date_to__isnull=False)

            if notification_type == SRBWhatsAppNotificationLog.TYPE_EXPIRED:
                branches = branches.filter(date_to__lt=today)
            elif notification_type == SRBWhatsAppNotificationLog.TYPE_EXPIRING_SOON:
                branches = branches.filter(date_to__gte=today, date_to__lte=end_date)

            for branch in branches:
                subscription = get_subscription_for_branch(tenant, branch.id)
                phone = get_salon_notification_phone(tenant, default_country_code)
                targets.append(
                    SubscriptionNotificationTarget(
                        salon=tenant,
                        branch_id=branch.id,
                        branch_name=branch.name,
                        expiry_date=branch.date_to,
                        subscription=subscription,
                        phone=phone,
                    )
                )

    return targets


def create_srb_notification_logs(
    notification_type,
    message_template,
    user=None,
    days_before=3,
    salon_ids=None,
    avoid_duplicate_today=False,
):
    config = get_srb_whatsapp_config()
    if config is None or not config.is_active:
        raise SRBWhatsAppError("SRB WhatsApp configuration is missing or inactive.")

    targets = collect_subscription_notification_targets(
        notification_type,
        days_before,
        salon_ids,
        config.default_country_code,
    )
    logs = []

    for target in targets:
        if avoid_duplicate_today and SRBWhatsAppNotificationLog.objects.filter(
            salon=target.salon,
            branch_id=target.branch_id,
            notification_type=notification_type,
            created_at__date=date.today(),
        ).exclude(status=SRBWhatsAppNotificationLog.STATUS_FAILED).exists():
            continue

        if not target.phone:
            logs.append(
                SRBWhatsAppNotificationLog.objects.create(
                    salon=target.salon,
                    subscription=target.subscription,
                    branch_id=target.branch_id,
                    branch_name=target.branch_name,
                    notification_type=notification_type,
                    provider=config.provider,
                    to_phone="",
                    message_body="",
                    status=SRBWhatsAppNotificationLog.STATUS_SKIPPED,
                    error_message="Salon owner phone number is missing.",
                    created_by=user,
                )
            )
            continue

        message_body = render_subscription_message(message_template, target, config)
        variables = {
            "body_params": [
                target.salon.name,
                target.branch_name,
                str(target.expiry_date),
                config.support_phone or getattr(settings, "SUPPORT_WHATSAPP_NUMBER", ""),
            ]
        }
        logs.append(
            SRBWhatsAppNotificationLog.objects.create(
                salon=target.salon,
                subscription=target.subscription,
                branch_id=target.branch_id,
                branch_name=target.branch_name,
                notification_type=notification_type,
                provider=config.provider,
                to_phone=target.phone,
                message_body=message_body,
                template_name=config.meta_template_name if config.provider == SRBWhatsAppConfig.PROVIDER_META else "",
                template_language=config.meta_template_language if config.provider == SRBWhatsAppConfig.PROVIDER_META else "",
                variables=variables,
                created_by=user,
            )
        )

    return logs


def create_new_subscription_notification_log(salon, branch_id, branch_name, expiry_date, subscription, user=None):
    config = get_srb_whatsapp_config()
    if config is None or not config.is_active:
        return None

    template = get_active_srb_template(SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION, require_auto=True)
    if template is None:
        return None

    dedupe_key = (
        f"srb:event:new-subscription:template:{template.id}:subscription:"
        f"{getattr(subscription, 'id', 'none')}:expiry:{expiry_date}"
    )
    existing = SRBWhatsAppNotificationLog.objects.filter(dedupe_key=dedupe_key).first()
    if existing:
        return existing

    phone = get_salon_notification_phone(salon, config.default_country_code)
    if not phone:
        return SRBWhatsAppNotificationLog.objects.create(
            salon=salon,
            subscription=subscription,
            branch_id=branch_id,
            branch_name=branch_name,
            notification_type=SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION,
            provider=config.provider,
            to_phone="",
            message_body="",
            template=template,
            template_name=template.name,
            status=SRBWhatsAppNotificationLog.STATUS_SKIPPED,
            error_message="Salon owner phone number is missing.",
            is_automatic=True,
            dedupe_key=dedupe_key,
            created_by=user,
        )

    message_body = render_subscription_message_from_values(template.body, salon, branch_name, expiry_date, config)
    return SRBWhatsAppNotificationLog.objects.create(
        salon=salon,
        subscription=subscription,
        branch_id=branch_id,
        branch_name=branch_name,
        notification_type=SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION,
        provider=config.provider,
        to_phone=phone,
        message_body=message_body,
        template=template,
        template_name=template.name,
        variables={
            "body_params": [
                salon.name,
                branch_name,
                str(expiry_date),
                config.support_phone or getattr(settings, "SUPPORT_WHATSAPP_NUMBER", ""),
            ]
        },
        is_automatic=True,
        dedupe_key=dedupe_key,
        created_by=user,
    )


def send_srb_notification(log):
    config = get_srb_whatsapp_config()
    if config is None or not config.is_active:
        raise SRBWhatsAppError("SRB WhatsApp configuration is missing or inactive.")

    if config.provider == SRBWhatsAppConfig.PROVIDER_CARTAT:
        return send_srb_cartat_notification(config, log)

    if config.provider == SRBWhatsAppConfig.PROVIDER_TWILIO:
        return send_srb_twilio_notification(config, log)

    return send_srb_meta_notification(config, log)


def send_srb_cartat_notification(config, log):
    access_token = config.cartat_access_token or getattr(settings, "CARTAT_ACCESS_TOKEN", "")
    endpoint = config.cartat_text_endpoint or getattr(settings, "CARTAT_TEXT_ENDPOINT", "https://api.cartat.net/message/text")
    if not access_token or not endpoint:
        raise SRBWhatsAppError("Cartat WhatsApp settings are incomplete.")

    payload = {
        "number": (getattr(log, "to_phone", "") or getattr(log, "phone", "")).lstrip("+"),
        "message": log.message_body,
    }
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
    }
    response = requests.post(endpoint, json=payload, headers=headers, timeout=20)
    try:
        data = response.json()
    except ValueError:
        data = {}

    if response.status_code >= 400 or data.get("status") == "fail":
        raise SRBWhatsAppError(data.get("message") or f"Cartat WhatsApp API error: {response.status_code} {response.text}")

    return {"external_id": data.get("id", ""), "response": data}


def send_srb_meta_notification(config, log):
    if not config.meta_phone_number_id or not config.meta_access_token:
        raise SRBWhatsAppError("Meta WhatsApp settings are incomplete.")

    base_url = getattr(settings, "WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v22.0")
    url = f"{base_url}/{config.meta_phone_number_id}/messages"
    variables = getattr(log, "variables", {}).get("body_params", [])
    components = []
    if variables:
        components.append(
            {
                "type": "body",
                "parameters": [{"type": "text", "text": str(value)} for value in variables],
            }
        )

    payload = {
        "messaging_product": "whatsapp",
        "to": (getattr(log, "to_phone", "") or getattr(log, "phone", "")).lstrip("+"),
        "type": "template",
        "template": {
            "name": config.meta_template_name,
            "language": {"code": config.meta_template_language},
            "components": components,
        },
    }
    headers = {
        "Authorization": f"Bearer {config.meta_access_token}",
        "Content-Type": "application/json",
    }

    response = requests.post(url, json=payload, headers=headers, timeout=15)
    if response.status_code >= 400:
        raise SRBWhatsAppError(f"Meta WhatsApp API error: {response.status_code} {response.text}")

    data = response.json()
    return {
        "external_id": data.get("messages", [{}])[0].get("id", ""),
        "response": data,
    }


def send_srb_twilio_notification(config, log):
    if not config.twilio_account_sid or not config.twilio_auth_token or not config.twilio_from_whatsapp_number:
        raise SRBWhatsAppError("Twilio WhatsApp settings are incomplete.")

    from twilio.rest import Client

    client = Client(config.twilio_account_sid, config.twilio_auth_token)
    from_phone = config.twilio_from_whatsapp_number
    if not from_phone.startswith("whatsapp:"):
        from_phone = format_twilio_whatsapp_phone(from_phone, config.default_country_code)

    message = client.messages.create(
        from_=from_phone,
        to=format_twilio_whatsapp_phone(
            getattr(log, "to_phone", "") or getattr(log, "phone", ""),
            config.default_country_code,
        ),
        body=log.message_body,
    )
    return {
        "external_id": message.sid,
        "response": {
            "sid": message.sid,
            "status": getattr(message, "status", ""),
        },
    }
