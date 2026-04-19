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


def send_template_message(config: WhatsAppBusinessConfig, to_phone: str, template: WhatsAppBusinessTemplate, variables: list):
    """
    Send a template message via WhatsApp Cloud API.
    variables: list of strings matching {{1}}, {{2}}, ...
    """
    base_url = getattr(settings, "WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v22.0")
    # url = f"{base_url}/{config.phone_number_id}/messages"

    #test
    url = f"{base_url}/912190148649763/messages"

    components = []
    if variables:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": v} for v in variables],
        })

    # payload = {
    #     "messaging_product": "whatsapp",
    #     "to": to_phone,
    #     "type": "template",
    #     "template": {
    #         "name": template.name,
    #         "language": {"code": template.language},
    #         "components": components,
    #     },
    # }

# test
    payload = {
        "messaging_product": "whatsapp",
        "to": "966559039573",
        "type": "template",
        "template": {
            "name": "jaspers_market_plain_text_v1",
            "language": {"code": "en_US"},
            "components": [
            {
                "type": "body",
                "parameters": [
                    {"type": "text", "text": "test message"}
                ]
            }
        ]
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
