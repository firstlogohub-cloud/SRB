from django.db import models
from members.models import CustomUser
from django.utils.translation import ugettext as _
from django_tenants.models import TenantMixin, DomainMixin

# Create your models here.
class Salon(TenantMixin):
    name = models.CharField(max_length=150)
    owner = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True)
    tax_status = models.BooleanField(default=False)
    tax_number = models.CharField(max_length=15,null=True)
    cr_number = models.CharField( max_length=10, blank=True, null=True, help_text="Commercial Registration Number (CRN)" )
    phone = models.CharField(max_length=10)
    logo = models.ImageField(_('image'),upload_to="logos",blank=True,null=True,default=None)
    demo = models.BooleanField(_('demo'),default=False)

    auto_create_schema = True
    def __str__(self):
        return self.name
    