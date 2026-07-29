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

    PROVIDER_META = "meta"
    PROVIDER_CARTAT = "cartat"

    PROVIDER_CHOICES = [
        (PROVIDER_CARTAT, "Cartat WhatsApp"),
        (PROVIDER_META, "Meta WhatsApp Cloud API"),
    ]

    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default=PROVIDER_CARTAT, null=True, blank=True)

    business_id = models.CharField(max_length=255, blank=True, help_text="WhatsApp Business Account ID")
    phone_number_id = models.CharField(max_length=255, blank=True, help_text="WhatsApp Phone Number ID")
    access_token = models.TextField(blank=True, help_text="Long-lived access token from Meta")
    verify_token = models.CharField(
        max_length=255,
        blank=True,
        help_text="Random string used to verify webhook calls",
    )
    cartat_access_token = models.TextField(blank=True, null=True)
    cartat_text_endpoint = models.CharField(max_length=255, default="https://api.cartat.net/message/text", null=True, blank=True)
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


class WhatsAppCRMSettings(models.Model):
    tenant = models.OneToOneField(
        settings.TENANT_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_crm_settings",
    )

    booking_confirmation_enabled = models.BooleanField(default=True)
    booking_reminder_enabled = models.BooleanField(default=True)
    booking_cancellation_enabled = models.BooleanField(default=True)
    reminder_hours_before = models.PositiveSmallIntegerField(default=3)
    channel_whatsapp = models.BooleanField(default=True)
    channel_sms = models.BooleanField(default=False)

    after_visit_enabled = models.BooleanField(default=True)
    after_visit_days = models.PositiveSmallIntegerField(default=2)
    after_visit_message = models.TextField(default="شكرا لزيارتك. يسعدنا خدمتك دائما.")
    inactive_enabled = models.BooleanField(default=True)
    inactive_days = models.PositiveSmallIntegerField(default=30)
    inactive_message = models.TextField(default="اشتقنا لك. احجز زيارتك القادمة واستمتع بخدمتنا.")
    birthday_enabled = models.BooleanField(default=False)
    birthday_message = models.TextField(default="كل عام وأنت بخير. لك عرض خاص من الصالون.")

    allow_promotional_messages = models.BooleanField(default=True)
    max_messages_per_day = models.PositiveIntegerField(default=500)
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    respect_opt_out = models.BooleanField(default=True)

    allow_otp = models.BooleanField(default=True)
    allow_notifications = models.BooleanField(default=True)
    allow_marketing = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "WhatsApp CRM settings for %s" % self.tenant


class WhatsAppCampaign(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_SENT = "sent"
    STATUS_SCHEDULED = "scheduled"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_SENT, "Sent"),
        (STATUS_SCHEDULED, "Scheduled"),
        (STATUS_FAILED, "Failed"),
    ]

    SEGMENT_ALL = "all"
    SEGMENT_VIP = "vip"
    SEGMENT_ACTIVE_30 = "active_30"
    SEGMENT_INACTIVE_30 = "inactive_30"
    SEGMENT_HIGH_SPENDERS = "high_spenders"
    SEGMENT_FOLLOW_UP = "follow_up"
    SEGMENT_CHOICES = [
        (SEGMENT_ALL, "All Customers"),
        (SEGMENT_VIP, "VIP Customers"),
        (SEGMENT_ACTIVE_30, "Visited in 30 Days"),
        (SEGMENT_INACTIVE_30, "Inactive 30 Days"),
        (SEGMENT_HIGH_SPENDERS, "High Spenders"),
        (SEGMENT_FOLLOW_UP, "Needs Follow-up"),
    ]

    tenant = models.ForeignKey(
        settings.TENANT_MODEL,
        on_delete=models.CASCADE,
        related_name="whatsapp_campaigns",
    )
    branch_id = models.PositiveIntegerField()
    name = models.CharField(max_length=150)
    segment = models.CharField(max_length=40, choices=SEGMENT_CHOICES, default=SEGMENT_ALL)
    message = models.TextField()
    send_later = models.BooleanField(default=False)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    recipient_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name
