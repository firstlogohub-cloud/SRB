from django.conf import settings
from django.db import models


class WhatsAppBusinessConfig(models.Model):
    """
    Per-tenant WhatsApp Cloud API configuration.
    One row per tenant.
    """
    tenant = models.OneToOneField(
        settings.TENANT_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_business_config",
    )

    business_id = models.CharField(max_length=255, help_text="WhatsApp Business Account ID")
    phone_number_id = models.CharField(max_length=255, help_text="WhatsApp Phone Number ID")
    access_token = models.TextField(help_text="Long-lived access token from Meta")
    verify_token = models.CharField(
        max_length=255,
        help_text="Random string used to verify webhook calls",
    )
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"WhatsApp config for {self.tenant}"


class WhatsAppBusinessTemplate(models.Model):
    """
    Local registry of templates for this tenant.
    Optionally synced with Cloud API.
    """
    CATEGORY_CHOICES = [
        ("MARKETING", "Marketing"),
        ("UTILITY", "Utility"),
        ("AUTHENTICATION", "Authentication"),
    ]

    tenant = models.ForeignKey(
        settings.TENANT_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_business_templates",
    )
    name = models.CharField(max_length=255)  # template name in Meta
    language = models.CharField(max_length=10, default="ar")  # "ar", "en", etc.
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="UTILITY")
    body = models.TextField(help_text="Template body with placeholders like {{1}}")
    meta_status = models.CharField(
        max_length=50,
        default="PENDING",
        help_text="Meta template status: PENDING, APPROVED, REJECTED, etc.",
    )
    meta_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Template ID returned by Cloud API (optional)",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("tenant", "name", "language")

    def __str__(self):
        return f"{self.name} ({self.language}) [{self.tenant}]"


class WhatsAppBusinessMessageLog(models.Model):
    """
    Log outgoing messages and their statuses.
    """
    STATUS_QUEUED = "QUEUED"
    STATUS_SENT = "SENT"
    STATUS_DELIVERED = "DELIVERED"
    STATUS_READ = "READ"
    STATUS_FAILED = "FAILED"

    STATUS_CHOICES = [
        (STATUS_QUEUED, "Queued"),
        (STATUS_SENT, "Sent"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_READ, "Read"),
        (STATUS_FAILED, "Failed"),
    ]

    tenant = models.ForeignKey(
        settings.TENANT_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_business_message_logs",
    )
    to_phone = models.CharField(max_length=20)
    # template = models.ForeignKey(
    #     WhatsAppBusinessTemplate,
    #     on_delete=models.SET_NULL,
    #     null=True,
    #     blank=True,
    #     related_name="messages",
    # )
    template=models.CharField(max_length=20, null=True)
    body = models.TextField(blank=True)
    media_url = models.URLField(blank=True)
    variables = models.JSONField(default=dict, blank=True)  # e.g. {"body_params": ["Ali", "My Salon", ...]}

    wa_message_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="WhatsApp message ID from Cloud API",
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_QUEUED)
    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def short_error(self):
        return (self.error_message[:75] + "...") if self.error_message and len(self.error_message) > 75 else self.error_message
