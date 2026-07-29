import requests
from django.conf import settings

from .models import WhatsAppBusinessConfig, WhatsAppBusinessTemplate


class WhatsAppCloudAPIError(Exception):
    pass


def get_tenant_whatsapp_config(tenant):
    try:
        return tenant.whatsapp_business_config
    except WhatsAppBusinessConfig.DoesNotExist:
        return None


def build_headers(config: WhatsAppBusinessConfig):
    return {
        "Authorization": f"Bearer {config.access_token}",
        "Content-Type": "application/json",
    }


def template_name_and_language(template):
    if hasattr(template, "name"):
        return template.name, template.language
    return str(template), getattr(settings, "WHATSAPP_OTP_TEMPLATE_LANGUAGE", "ar")


def normalize_meta_whatsapp_phone(phone):
    return "".join(ch for ch in str(phone or "") if ch.isdigit())


def normalize_cartat_whatsapp_phone(phone):
    digits = normalize_meta_whatsapp_phone(phone)
    default_country_code = getattr(settings, "WHATSAPP_OTP_DEFAULT_COUNTRY_CODE", "966").lstrip("+")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0") and default_country_code:
        digits = default_country_code + digits[1:]
    elif len(digits) == 9 and default_country_code:
        digits = default_country_code + digits
    return digits


def send_cartat_message(config: WhatsAppBusinessConfig, to_phone: str, message_text: str):
    access_token = getattr(config, "cartat_access_token", "")
    endpoint = getattr(config, "cartat_text_endpoint", "") or "https://api.cartat.net/message/text"
    if not access_token:
        raise WhatsAppCloudAPIError("Cartat access token is missing.")

    payload = {
        "number": normalize_cartat_whatsapp_phone(to_phone),
        "message": message_text,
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
        raise WhatsAppCloudAPIError(data.get("message") or f"Cartat WhatsApp API error: {response.status_code} {response.text}")

    return {"messages": [{"id": data.get("id", "")}]}


def send_template_message(config: WhatsAppBusinessConfig, to_phone: str, template: WhatsAppBusinessTemplate, variables: list):
    """
    Send a template message via WhatsApp Cloud API.
    variables: list of strings matching {{1}}, {{2}}, ...
    """
    if getattr(config, "provider", WhatsAppBusinessConfig.PROVIDER_META) == WhatsAppBusinessConfig.PROVIDER_CARTAT:
        message_text = variables[0] if variables else ""
        return send_cartat_message(config, to_phone, message_text)

    base_url = getattr(settings, "WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v22.0")
    url = f"{base_url}/{config.phone_number_id}/messages"
    template_name, template_language = template_name_and_language(template)

    components = []
    if variables:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": v} for v in variables],
        })

    payload = {
        "messaging_product": "whatsapp",
        "to": normalize_meta_whatsapp_phone(to_phone),
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": template_language},
            "components": components,
        },
    }

    response = requests.post(url, json=payload, headers=build_headers(config), timeout=10)
    if response.status_code >= 400:
        raise WhatsAppCloudAPIError(f"Error from WhatsApp API: {response.status_code} {response.text}")

    return response.json()


def create_default_templates_for_tenant(tenant):
    """
    Create a couple of default templates in our DB.

    OPTIONAL: you can extend this to also create templates via Cloud API
    using the /message_templates endpoint.
    """
    defaults = [
        {
            "name": "appointment_reminder",
            "language": "ar",
            "category": "UTILITY",
            "body": "مرحباً {{1}}، لديك موعد في صالون {{2}} بتاريخ {{3}} الساعة {{4}}.",
        },
        {
            "name": "invoice_message",
            "language": "ar",
            "category": "UTILITY",
            "body": "مرحباً {{1}}، هذه فاتورتك من صالون {{2}}. شكراً لزيارتك.",
        },
    ]

    config = get_tenant_whatsapp_config(tenant)
    if config is None or not config.is_active:
        return

    for t in defaults:
        WhatsAppBusinessTemplate.objects.get_or_create(
            tenant=tenant,
            name=t["name"],
            language=t["language"],
            defaults={
                "category": t["category"],
                "body": t["body"],
                "meta_status": "PENDING",
            },
        )

def create_template_in_cloud_api(config, template: WhatsAppBusinessTemplate):
    """
    Creates a WhatsApp template via Cloud API.
    Meta will review it and return status = PENDING.
    """

    base_url = getattr(settings, "WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v20.0")
    url = f"{base_url}/{config.business_id}/message_templates"

    payload = {
        "name": template.name,
        "category": template.category,
        "language": template.language,
        "components": [
            {
                "type": "BODY",
                "text": template.body,
            }
        ]
    }

    response = requests.post(url, json=payload, headers=build_headers(config), timeout=10)

    if response.status_code >= 400:
        raise WhatsAppCloudAPIError(f"Template creation failed: {response.status_code} {response.text}")

    return response.json()
