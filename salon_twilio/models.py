from django.conf import settings
from django.db import models
from django.utils import timezone
from tenants.models import Salon
from main.models import Order, Customer


class TwilioWhatsAppConfig(models.Model):
    """
    Per-tenant Twilio WhatsApp configuration.
    One instance per tenant (e.g. Salon).
    """

    account_sid = models.CharField(max_length=64)
    auth_token = models.CharField(max_length=128)
    from_whatsapp_number = models.CharField(max_length=32)

    # If using django-tenants, relate to the tenant model.
    # Replace "YourTenantModel" with your actual tenant class.
    tenant = models.OneToOneField(
        Salon,
        on_delete=models.CASCADE,
        related_name="twilio_whatsapp_config",
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Twilio WhatsApp config"
        verbose_name_plural = "Twilio WhatsApp configs"

    def __str__(self):
        return f"Twilio WhatsApp Config for {self.tenant}"


class WhatsAppTemplate(models.Model):
    """
    Global template definition, stored per-tenant if you want
    to override template names or languages.
    """

    TEMPLATE_TYPE_TEXT = "text_message"
    TEMPLATE_TYPE_PDF_INVOICE = "pdf_invoice_message"

    TEMPLATE_TYPE_CHOICES = (
        (TEMPLATE_TYPE_TEXT, "Text message"),
        (TEMPLATE_TYPE_PDF_INVOICE, "PDF invoice message"),
    )

    template_type = models.CharField(
        max_length=32, choices=TEMPLATE_TYPE_CHOICES, unique=True
    )
    twilio_template_name = models.CharField(max_length=128)
    language_code = models.CharField(max_length=5, default="en")

    # Optional tenant override; if null, can act as shared global
    tenant = models.ForeignKey(
        Salon,
        on_delete=models.CASCADE,
        related_name="whatsapp_templates",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "WhatsApp template"
        verbose_name_plural = "WhatsApp templates"
        unique_together = ("tenant", "template_type")

    def __str__(self):
        tenant_label = self.tenant or "GLOBAL"
        return f"{self.template_type} ({tenant_label})"


class WhatsAppMessageLog(models.Model):
    """
    Log of outgoing WhatsApp messages per tenant.
    """

    STATUS_PENDING = "pending"
    STATUS_SENT = "sent"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = (
        (STATUS_PENDING, "Pending"),
        (STATUS_SENT, "Sent"),
        (STATUS_FAILED, "Failed"),
    )

    to_phone_number = models.CharField(max_length=32)
    from_phone_number = models.CharField(max_length=32)
    template = models.ForeignKey(
        WhatsAppTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="message_logs",
    )
    body = models.TextField(blank=True)
    media_url = models.URLField(blank=True)
    twilio_sid = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    error_message = models.TextField(blank=True)

    tenant = models.ForeignKey(
        Salon,
        on_delete=models.CASCADE,
        related_name="whatsapp_message_logs",
    )

    # Optional relations to your domain models
    customer = models.ForeignKey(
        Customer,  # replace with actual customer model path
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    order = models.ForeignKey(
        Order,  # replace with actual order model path
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"WhatsApp to {self.to_phone_number} ({self.status})"
