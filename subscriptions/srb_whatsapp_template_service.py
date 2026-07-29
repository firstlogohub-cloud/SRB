from datetime import date
from string import Formatter

from django.conf import settings

from .srb_whatsapp_errors import SRBWhatsAppError


VARIABLE_DEFINITIONS = {
    "salon_name": "اسم الصالون",
    "branch_name": "اسم الفرع",
    "expiry_date": "تاريخ انتهاء الاشتراك",
    "support_phone": "رقم الدعم",
    "customer_name": "اسم العميل",
    "subscription_name": "اسم الباقة",
    "subscription_status": "حالة الاشتراك",
    "remaining_days": "الأيام المتبقية",
    "renewal_link": "رابط التجديد",
    "payment_amount": "مبلغ الدفع",
    "branch_phone": "رقم الفرع",
}


def extract_template_variables(message_body):
    variables = []
    for _literal, field_name, _format_spec, _conversion in Formatter().parse(message_body or ""):
        if field_name and field_name not in variables:
            variables.append(field_name)
    return variables


def validate_template_variables(message_body, allowed_variables=None):
    allowed = set(allowed_variables or VARIABLE_DEFINITIONS)
    variables = extract_template_variables(message_body)
    unknown = sorted(set(variables) - allowed)
    if unknown:
        raise SRBWhatsAppError(
            "Unknown WhatsApp variable(s): " + ", ".join("{" + name + "}" for name in unknown)
        )
    return variables


def build_subscription_context(target, config):
    subscription = getattr(target, "subscription", None)
    expiry_date = getattr(target, "expiry_date", None)
    remaining_days = ""
    subscription_status = ""
    if expiry_date:
        remaining_days = (expiry_date - date.today()).days
        subscription_status = "active" if remaining_days >= 0 else "expired"

    package = getattr(subscription, "package", None) if subscription else None
    payment_amount = getattr(subscription, "total", "") if subscription else ""
    renewal_base = getattr(settings, "FRONTEND_BASE_URL", "").rstrip("/")
    return {
        "salon_name": getattr(getattr(target, "salon", None), "name", ""),
        "branch_name": getattr(target, "branch_name", ""),
        "expiry_date": expiry_date or "",
        "support_phone": getattr(config, "support_phone", "")
        or getattr(settings, "SUPPORT_WHATSAPP_NUMBER", ""),
        "customer_name": "",
        "subscription_name": getattr(package, "name", "") if package else "",
        "subscription_status": subscription_status,
        "remaining_days": remaining_days,
        "renewal_link": f"{renewal_base}/members/subscribe/plans" if renewal_base else "",
        "payment_amount": payment_amount,
        "branch_phone": "",
    }


def build_salon_context(salon, config, extra_values=None):
    values = {
        "salon_name": getattr(salon, "name", ""),
        "branch_name": "",
        "expiry_date": "",
        "support_phone": getattr(config, "support_phone", "")
        or getattr(settings, "SUPPORT_WHATSAPP_NUMBER", ""),
        "customer_name": "",
        "subscription_name": "",
        "subscription_status": "",
        "remaining_days": "",
        "renewal_link": getattr(settings, "FRONTEND_BASE_URL", "").rstrip("/")
        + "/members/subscribe/plans",
        "payment_amount": "",
        "branch_phone": "",
    }
    values.update(extra_values or {})
    return values


def render_srb_whatsapp_message(message_body, values):
    variables = validate_template_variables(message_body)
    missing = [
        name
        for name in variables
        if name not in values or values[name] is None or str(values[name]).strip() == ""
    ]
    if missing:
        raise SRBWhatsAppError(
            "Missing value for WhatsApp variable(s): "
            + ", ".join("{" + name + "}" for name in missing)
        )
    try:
        rendered = (message_body or "").format(**values)
    except (KeyError, ValueError) as exc:
        raise SRBWhatsAppError(f"Invalid WhatsApp message template: {exc}")
    unresolved = extract_template_variables(rendered)
    if unresolved:
        raise SRBWhatsAppError(
            "Unresolved WhatsApp variable(s): "
            + ", ".join("{" + name + "}" for name in unresolved)
        )
    return rendered, {name: str(values[name]) for name in variables}
