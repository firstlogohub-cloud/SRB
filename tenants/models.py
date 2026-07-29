from django.db import models
from members.models import CustomUser
from django.utils.translation import ugettext as _
from django_tenants.models import TenantMixin, DomainMixin

# Create your models here.
class Salon(TenantMixin):
    PLAN_BASIC = "basic"
    PLAN_PREMIUM = "premium"
    SUBSCRIPTION_MONTHLY = "monthly"
    SUBSCRIPTION_SECONDARY = "secondary"
    PLAN_CHOICES = [
        (PLAN_BASIC, _("Basic")),
        (PLAN_PREMIUM, _("Premium")),
    ]
    SUBSCRIPTION_TYPE_CHOICES = [
        (SUBSCRIPTION_MONTHLY, _("Monthly subscription")),
        (SUBSCRIPTION_SECONDARY, _("Secondary subscription")),
    ]

    name = models.CharField(max_length=150)
    owner = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True)
    tax_status = models.BooleanField(default=False)
    tax_number = models.CharField(max_length=15,null=True)
    cr_number = models.CharField( max_length=10, blank=True, null=True, help_text="Commercial Registration Number (CRN)" )
    phone = models.CharField(max_length=20)
    logo = models.ImageField(_('image'),upload_to="logos",blank=True,null=True,default=None)
    demo = models.BooleanField(_('demo'),default=False)
    subscription_plan = models.CharField(max_length=20, choices=PLAN_CHOICES, blank=True, null=True)
    subscription_type = models.CharField(max_length=20, choices=SUBSCRIPTION_TYPE_CHOICES, blank=True, null=True)
    trial_days = models.PositiveSmallIntegerField(blank=True, null=True)
    crm_enabled = models.BooleanField(blank=True, null=True)
    booking_enabled = models.BooleanField(blank=True, null=True)

    auto_create_schema = True
    def __str__(self):
        return self.name

    @property
    def has_legacy_full_access(self):
        return self.subscription_plan is None

    @property
    def has_crm_access(self):
        if self.has_legacy_full_access:
            return True
        return self.subscription_plan == self.PLAN_PREMIUM and self.crm_enabled is not False

    @property
    def has_booking_access(self):
        if self.has_legacy_full_access:
            return True
        return self.subscription_plan == self.PLAN_PREMIUM and self.booking_enabled is not False
