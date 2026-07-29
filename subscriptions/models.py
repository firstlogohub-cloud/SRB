from django.db import models
from tenants.models import Salon
from members.models import CustomUser,Package
from django.utils.translation import get_language, gettext_lazy as _
from datetime import date


# Create your models here.
# class Package(models.Model):
#     name = models.CharField(max_length=60,null=True)  
#     days = models.IntegerField(null=True)   
#     price = models.DecimalField(max_digits=10, decimal_places=2,default=0) 

# migration done
# fixed datetime
class Subscription(models.Model):
    salon = models.ForeignKey(Salon, on_delete=models.CASCADE,null=True)
    branch_id = models.IntegerField(null=True, db_index=True)
    date_from = models.DateField(null=True)
    date_to = models.DateField(null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    tax = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    paid = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    support = models.ForeignKey(CustomUser, on_delete=models.CASCADE,null=True)
    package = models.ForeignKey(Package, on_delete=models.CASCADE,null=True)
    created_at = models.DateTimeField(null=True,auto_now_add=True)
   
# migration done
# fixed datetime
class Payments(models.Model):
    METHOD_CARD = "card"
    METHOD_MADA = "mada"
    METHOD_TABBY = "tabby"
    METHOD_TAMARA = "tamara"
    METHOD_APPLE_PAY = "apple_pay"
    METHOD_STC_PAY = "stc_pay"
    METHOD_BANK_TRANSFER = "bank_transfer"

    PAYMENT_METHOD_CHOICES = [
        (METHOD_CARD, _("Card")),
        (METHOD_MADA, _("Mada")),
        (METHOD_TABBY, _("Tabby")),
        (METHOD_TAMARA, _("Tamara")),
        (METHOD_APPLE_PAY, _("Apple Pay")),
        (METHOD_STC_PAY, _("STC Pay")),
        (METHOD_BANK_TRANSFER, _("Bank transfer")),
    ]

    STATUS_PENDING_REVIEW = "pending_review"
    STATUS_PENDING_GATEWAY = "pending_gateway"
    STATUS_PAID = "paid"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING_REVIEW, _("Pending review")),
        (STATUS_PENDING_GATEWAY, _("Pending gateway")),
        (STATUS_PAID, _("Paid")),
        (STATUS_REJECTED, _("Rejected")),
    ]

    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE,null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    branch_id = models.IntegerField(null=True, db_index=True)
    support = models.ForeignKey(CustomUser, on_delete=models.CASCADE,null=True)
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHOD_CHOICES, default=METHOD_BANK_TRANSFER, null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_PENDING_REVIEW, db_index=True, null=True, blank=True)
    reference = models.CharField(max_length=255, blank=True, null=True)
    receipt_file = models.FileField(upload_to="subscription_receipts", null=True, blank=True)
    card_brand = models.CharField(max_length=30, blank=True, null=True)
    card_last4 = models.CharField(max_length=4, blank=True, null=True)
    metadata = models.JSONField(default=dict, blank=True, null=True)
    created_at = models.DateTimeField(null=True,auto_now_add=True)


class SRBWhatsAppConfig(models.Model):
    PROVIDER_META = "meta"
    PROVIDER_TWILIO = "twilio"
    PROVIDER_CARTAT = "cartat"

    PROVIDER_CHOICES = [
        (PROVIDER_META, _("Meta WhatsApp Cloud API")),
        (PROVIDER_TWILIO, _("Twilio WhatsApp")),
        (PROVIDER_CARTAT, _("Cartat WhatsApp")),
    ]

    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default=PROVIDER_META)

    meta_phone_number_id = models.CharField(max_length=255, blank=True)
    meta_access_token = models.TextField(blank=True)
    meta_template_name = models.CharField(max_length=255, default="srb_subscription_notice")
    meta_template_language = models.CharField(max_length=20, default="ar")

    twilio_account_sid = models.CharField(max_length=255, blank=True)
    twilio_auth_token = models.CharField(max_length=255, blank=True)
    twilio_from_whatsapp_number = models.CharField(max_length=50, blank=True)

    cartat_access_token = models.TextField(blank=True)
    cartat_text_endpoint = models.CharField(max_length=255, default="https://api.cartat.net/message/text")

    default_country_code = models.CharField(max_length=8, default="966")
    support_phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "SRB WhatsApp configuration"


class SRBWhatsAppTemplateCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class SRBWhatsAppNotificationLog(models.Model):
    TYPE_NEW_SUBSCRIPTION = "new_subscription"
    TYPE_EXPIRED = "expired"
    TYPE_EXPIRING_SOON = "expiring_soon"
    TYPE_MANUAL = "manual"

    TYPE_CHOICES = [
        (TYPE_NEW_SUBSCRIPTION, _("New subscription")),
        (TYPE_EXPIRED, _("Expired subscription")),
        (TYPE_EXPIRING_SOON, _("Expiring soon")),
        (TYPE_MANUAL, _("Manual message")),
    ]

    STATUS_QUEUED = "QUEUED"
    STATUS_SENT = "SENT"
    STATUS_FAILED = "FAILED"
    STATUS_SKIPPED = "SKIPPED"

    STATUS_CHOICES = [
        (STATUS_QUEUED, "Queued"),
        (STATUS_SENT, "Sent"),
        (STATUS_FAILED, "Failed"),
        (STATUS_SKIPPED, "Skipped"),
    ]

    salon = models.ForeignKey(Salon, on_delete=models.CASCADE, related_name="srb_whatsapp_notifications")
    subscription = models.ForeignKey(Subscription, on_delete=models.SET_NULL, null=True, blank=True)
    branch_id = models.IntegerField(null=True, blank=True, db_index=True)
    branch_name = models.CharField(max_length=255, blank=True)

    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    provider = models.CharField(max_length=20, blank=True)
    to_phone = models.CharField(max_length=30)
    message_body = models.TextField()
    template_name = models.CharField(max_length=255, blank=True)
    template_language = models.CharField(max_length=20, blank=True)
    variables = models.JSONField(default=dict, blank=True)
    template = models.ForeignKey(
        "SRBWhatsAppTemplate",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notification_logs",
    )
    automation = models.ForeignKey(
        "SRBWhatsAppAutomation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="logs",
    )
    campaign = models.ForeignKey(
        "SRBWhatsAppCampaign",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notification_logs",
    )

    external_message_id = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_QUEUED)
    error_message = models.TextField(blank=True)
    provider_response = models.JSONField(default=dict, blank=True, null=True)
    attempt_count = models.PositiveSmallIntegerField(default=0, null=True, blank=True)
    is_automatic = models.BooleanField(default=False, null=True, blank=True)
    is_test = models.BooleanField(default=False, null=True, blank=True)
    dedupe_key = models.CharField(max_length=255, unique=True, null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def short_error(self):
        if self.error_message and len(self.error_message) > 75:
            return self.error_message[:75] + "..."
        return self.error_message


class SRBWhatsAppTemplate(models.Model):
    USAGE_AUTOMATION = "automation"
    USAGE_MANUAL = "manual"
    USAGE_BOTH = "both"
    USAGE_CHOICES = [
        (USAGE_AUTOMATION, _("Automatic notification")),
        (USAGE_MANUAL, _("Manual message")),
        (USAGE_BOTH, _("Automatic and manual (legacy)")),
    ]

    name = models.CharField(max_length=120)
    notification_type = models.CharField(max_length=80)
    body = models.TextField()
    category = models.ForeignKey(
        SRBWhatsAppTemplateCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="templates",
    )
    usage_type = models.CharField(max_length=20, choices=USAGE_CHOICES, default=USAGE_MANUAL, null=True, blank=True)
    variables = models.JSONField(default=list, blank=True, null=True)
    days_before = models.PositiveIntegerField(default=3)
    auto_send = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False, null=True, blank=True)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_srb_whatsapp_templates",
    )
    updated_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_srb_whatsapp_templates",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["notification_type", "name"]

    def __str__(self):
        return self.name

    def display_notification_type(self):
        labels = dict(SRBWhatsAppNotificationLog.TYPE_CHOICES)
        return labels.get(self.notification_type, self.notification_type)

    def is_system_auto_type(self):
        return self.notification_type in {
            SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION,
            SRBWhatsAppNotificationLog.TYPE_EXPIRED,
            SRBWhatsAppNotificationLog.TYPE_EXPIRING_SOON,
        }


class SRBWhatsAppAutomation(models.Model):
    EVENT_EXPIRING = "subscription_expiring"
    EVENT_EXPIRED = "subscription_expired"
    EVENT_RENEWED = "subscription_renewed"
    EVENT_ACTIVATED = "subscription_activated"
    EVENT_DEACTIVATED = "subscription_deactivated"
    EVENT_PAYMENT_SUCCEEDED = "payment_succeeded"
    EVENT_PAYMENT_FAILED = "payment_failed"
    EVENT_CHOICES = [
        (EVENT_EXPIRING, _("Subscription expiring")),
        (EVENT_EXPIRED, _("Subscription expired")),
        (EVENT_RENEWED, _("Subscription renewed")),
        (EVENT_ACTIVATED, _("Subscription activated")),
        (EVENT_DEACTIVATED, _("Subscription deactivated")),
        (EVENT_PAYMENT_SUCCEEDED, _("Payment succeeded")),
        (EVENT_PAYMENT_FAILED, _("Payment failed")),
    ]

    AUDIENCE_ALL_SALONS = "all_salons"
    AUDIENCE_SELECTED_SALONS = "selected_salons"
    AUDIENCE_CHOICES = [
        (AUDIENCE_ALL_SALONS, _("All salons")),
        (AUDIENCE_SELECTED_SALONS, _("Selected salons")),
    ]

    name = models.CharField(max_length=150)
    event = models.CharField(max_length=50, choices=EVENT_CHOICES, db_index=True)
    template = models.ForeignKey(
        SRBWhatsAppTemplate,
        on_delete=models.PROTECT,
        related_name="automations",
    )
    days_before = models.PositiveIntegerField(default=0)
    send_date = models.DateField(null=True, blank=True)
    send_time = models.TimeField(null=True, blank=True)
    audience_type = models.CharField(
        max_length=30,
        choices=AUDIENCE_CHOICES,
        default=AUDIENCE_ALL_SALONS,
    )
    target_salons = models.ManyToManyField(Salon, blank=True, related_name="srb_whatsapp_automations")
    audience_filters = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    auto_send = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_srb_whatsapp_automations",
    )
    updated_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_srb_whatsapp_automations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["event", "-days_before", "name"]
        permissions = [
            ("access_srb_whatsapp", "Can access SRB WhatsApp"),
            ("activate_srb_whatsapp_automation", "Can activate SRB WhatsApp automation"),
            ("test_srb_whatsapp_automation", "Can test SRB WhatsApp automation"),
            ("view_srb_whatsapp_notification_logs", "Can view SRB WhatsApp notification logs"),
        ]

    def __str__(self):
        return self.name


class SRBWhatsAppCampaign(models.Model):
    TYPE_GENERAL = "general"
    TYPE_MARKETING = "marketing"
    TYPE_GREETING = "greeting"
    TYPE_ADMINISTRATIVE = "administrative"
    TYPE_SUPPORT = "support"
    TYPE_CHOICES = [
        (TYPE_GENERAL, _("General")),
        (TYPE_MARKETING, _("Marketing")),
        (TYPE_GREETING, _("Greeting")),
        (TYPE_ADMINISTRATIVE, _("Administrative")),
        (TYPE_SUPPORT, _("Technical support")),
    ]

    STATUS_DRAFT = "draft"
    STATUS_QUEUED = "queued"
    STATUS_PROCESSING = "processing"
    STATUS_COMPLETED = "completed"
    STATUS_PARTIAL = "partial"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_DRAFT, _("Draft")),
        (STATUS_QUEUED, _("Queued")),
        (STATUS_PROCESSING, _("Processing")),
        (STATUS_COMPLETED, _("Completed")),
        (STATUS_PARTIAL, _("Partially completed")),
        (STATUS_FAILED, _("Failed")),
    ]

    name = models.CharField(max_length=160)
    message_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default=TYPE_GENERAL)
    template = models.ForeignKey(
        SRBWhatsAppTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaigns",
    )
    message_body = models.TextField()
    audience_type = models.CharField(max_length=40, default="selected_salons")
    audience_filters = models.JSONField(default=dict, blank=True)
    recipient_count = models.PositiveIntegerField(default=0)
    sent_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="srb_whatsapp_campaigns",
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [
            ("send_srb_whatsapp_manual", "Can send manual SRB WhatsApp messages"),
            ("send_srb_whatsapp_bulk", "Can send bulk SRB WhatsApp messages"),
            ("view_srb_whatsapp_message_logs", "Can view SRB WhatsApp message logs"),
        ]

    def __str__(self):
        return self.name


class SRBWhatsAppCampaignRecipient(models.Model):
    campaign = models.ForeignKey(
        SRBWhatsAppCampaign,
        on_delete=models.CASCADE,
        related_name="recipients",
    )
    salon = models.ForeignKey(Salon, on_delete=models.SET_NULL, null=True, blank=True)
    recipient_name = models.CharField(max_length=180, blank=True)
    phone = models.CharField(max_length=30)
    message_body = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=SRBWhatsAppNotificationLog.STATUS_CHOICES,
        default=SRBWhatsAppNotificationLog.STATUS_QUEUED,
    )
    provider = models.CharField(max_length=20, blank=True)
    provider_response = models.JSONField(default=dict, blank=True)
    external_message_id = models.CharField(max_length=255, blank=True)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "salon", "phone"],
                name="unique_srb_campaign_recipient",
            )
        ]

    def __str__(self):
        return f"{self.campaign} - {self.recipient_name or self.phone}"


class Notification(models.Model):
    SCOPE_SRB = "srb"
    SCOPE_SALON = "salon"
    SCOPE_BRANCH = "branch"
    SCOPE_USER = "user"

    SCOPE_CHOICES = [
        (SCOPE_SRB, _("SRB")),
        (SCOPE_SALON, _("Salon")),
        (SCOPE_BRANCH, _("Branch")),
        (SCOPE_USER, _("User")),
    ]

    TYPE_SYSTEM = "system"
    TYPE_SUBSCRIPTION = "subscription"
    TYPE_BOOKING = "booking"
    TYPE_WHATSAPP = "whatsapp"
    TYPE_FINANCE = "finance"

    TYPE_CHOICES = [
        (TYPE_SYSTEM, _("System")),
        (TYPE_SUBSCRIPTION, _("Subscription")),
        (TYPE_BOOKING, _("Booking")),
        (TYPE_WHATSAPP, _("WhatsApp")),
        (TYPE_FINANCE, _("Finance")),
    ]

    PRIORITY_INFO = "info"
    PRIORITY_SUCCESS = "success"
    PRIORITY_WARNING = "warning"
    PRIORITY_DANGER = "danger"

    PRIORITY_CHOICES = [
        (PRIORITY_INFO, _("Info")),
        (PRIORITY_SUCCESS, _("Success")),
        (PRIORITY_WARNING, _("Warning")),
        (PRIORITY_DANGER, _("Danger")),
    ]

    scope = models.CharField(max_length=20, choices=SCOPE_CHOICES, default=SCOPE_USER, db_index=True)
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default=TYPE_SYSTEM, db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_INFO, db_index=True)
    title = models.CharField(max_length=180)
    body = models.TextField(blank=True)
    action_url = models.CharField(max_length=500, blank=True)
    salon = models.ForeignKey(Salon, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications")
    branch_id = models.IntegerField(null=True, blank=True, db_index=True)
    target_user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True, related_name="targeted_notifications")
    actor = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_notifications")
    unique_key = models.CharField(max_length=180, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["scope", "salon", "branch_id", "created_at"]),
            models.Index(fields=["target_user", "created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["unique_key"],
                condition=~models.Q(unique_key=""),
                name="unique_non_empty_notification_key",
            )
        ]

    def __str__(self):
        return self.title

    def is_arabic(self):
        return (get_language() or "").startswith("ar")

    def display_title(self):
        if not self.is_arabic():
            return self.title

        if self.notification_type == self.TYPE_SUBSCRIPTION:
            if self.unique_key.startswith("subscription:expired"):
                return "انتهاء الاشتراك"
            if self.unique_key.startswith("subscription:expiring"):
                return "قرب انتهاء الاشتراك"
            if self.unique_key.startswith("subscription:new"):
                return "اشتراك جديد"
            if self.unique_key.startswith("subscription:activated"):
                return "تم تفعيل الاشتراك"
            if self.unique_key.startswith("subscription:renewed"):
                return "تم تجديد الاشتراك"
            return "تنبيه اشتراك"

        if self.notification_type == self.TYPE_BOOKING:
            return "حجز جديد"
        if self.notification_type == self.TYPE_WHATSAPP:
            return "تنبيه واتساب"
        if self.notification_type == self.TYPE_FINANCE:
            return "تنبيه مالي"
        return self.title

    def display_body(self):
        if not self.is_arabic():
            return self.body

        salon_name = self.salon.name if self.salon_id and self.salon else ""
        date_to = (self.metadata or {}).get("date_to")

        if self.notification_type == self.TYPE_SUBSCRIPTION:
            if self.unique_key.startswith("subscription:expired"):
                return "انتهى اشتراك %s%s." % (
                    salon_name,
                    " بتاريخ %s" % date_to if date_to else "",
                )
            if self.unique_key.startswith("subscription:expiring"):
                days_text = ""
                if date_to:
                    try:
                        remaining_days = (date.fromisoformat(date_to) - date.today()).days
                        days_text = " خلال %s يوم" % remaining_days if remaining_days >= 0 else ""
                    except (TypeError, ValueError):
                        days_text = ""
                return "اشتراك %s سينتهي%s%s." % (
                    salon_name,
                    days_text,
                    " بتاريخ %s" % date_to if date_to else "",
                )
            if self.unique_key.startswith("subscription:new"):
                return "تم إنشاء اشتراك جديد%s." % (" لـ %s" % salon_name if salon_name else "")
            if self.unique_key.startswith("subscription:activated"):
                return "تم تفعيل اشتراك الفرع بنجاح."
            if self.unique_key.startswith("subscription:renewed"):
                return "تم تجديد اشتراك الفرع%s." % (" حتى %s" % date_to if date_to else "")

        if self.notification_type == self.TYPE_BOOKING:
            return "تم تسجيل حجز جديد للفرع."

        return self.body

    def display_type(self):
        if not self.is_arabic():
            return self.get_notification_type_display()
        labels = {
            self.TYPE_SYSTEM: "النظام",
            self.TYPE_SUBSCRIPTION: "اشتراك",
            self.TYPE_BOOKING: "حجز",
            self.TYPE_WHATSAPP: "واتساب",
            self.TYPE_FINANCE: "مالي",
        }
        return labels.get(self.notification_type, self.get_notification_type_display())

    def display_priority(self):
        if not self.is_arabic():
            return self.get_priority_display()
        labels = {
            self.PRIORITY_INFO: "معلومة",
            self.PRIORITY_SUCCESS: "نجاح",
            self.PRIORITY_WARNING: "تحذير",
            self.PRIORITY_DANGER: "هام",
        }
        return labels.get(self.priority, self.get_priority_display())


class NotificationRead(models.Model):
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="reads")
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="notification_reads")
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("notification", "user")
        indexes = [
            models.Index(fields=["user", "read_at"]),
        ]

