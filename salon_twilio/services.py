from django.conf import settings
from twilio.rest import Client
from .models import TwilioWhatsAppConfig, WhatsAppTemplate, WhatsAppMessageLog


def get_tenant_twilio_config(tenant):
    try:
        config = tenant.twilio_whatsapp_config
        if not config.is_active:
            return None
        return config
    except TwilioWhatsAppConfig.DoesNotExist:
        return None


def build_twilio_client(config: TwilioWhatsAppConfig):
    return Client(config.account_sid, config.auth_token)


def get_template_for_tenant(tenant, template_type):
    try:
        return WhatsAppTemplate.objects.get(tenant=tenant, template_type=template_type)
    except WhatsAppTemplate.DoesNotExist:
        # fallback to global template if exists
        return WhatsAppTemplate.objects.filter(
            tenant__isnull=True, template_type=template_type
        ).first()


def create_message_log(
    tenant,
    to_phone_number,
    template,
    body,
    media_url="",
    customer=None,
    order=None,
):
    return WhatsAppMessageLog.objects.create(
        tenant=tenant,
        to_phone_number=to_phone_number,
        from_phone_number="",
        template=template,
        body=body,
        media_url=media_url or "",
        customer=customer,
        order=order,
    )
