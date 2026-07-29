from pickle import TRUE
from django.db import models
from main.models import Branch, Customer,Employee,Branch,Order,Service 
from members.models import CustomUser
from django.utils.translation import ugettext_lazy as _
# Create your models here.

# migration done
class BookingShifts(models.Model):
    week_day = models.CharField(_("week_day"),max_length=30)
    shift_start = models.TimeField(_("shift_start"),null=True)
    shift_end = models.TimeField(_("shift_end"),null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
class EmployeeSchedules(models.Model):
    employee = models.ForeignKey(Employee,verbose_name=_('employee'), on_delete=models.CASCADE, null=True)
    branch = models.ForeignKey(Branch,verbose_name=_('branch'), on_delete=models.CASCADE, null=True)
    schedule_start = models.TimeField(null=True)
    schedule_end = models.TimeField(null=True)
    shift_start = models.TimeField(null=True)
    shift_end = models.TimeField(null=True)
    appointment_date = models.DateField(null=True)
    block_at = models.DateTimeField(null=True)
    is_admin = models.BooleanField(_('status'),default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

# migration done
# fixed datetime
class Bookings(models.Model) :
    APPROVAL_PENDING = "pending"
    APPROVAL_CONFIRMED = "confirmed"
    APPROVAL_REJECTED = "rejected"
    APPROVAL_CHOICES = (
        (APPROVAL_PENDING, _("Pending")),
        (APPROVAL_CONFIRMED, _("Confirmed")),
        (APPROVAL_REJECTED, _("Rejected")),
    )
    branch = models.ForeignKey(Branch,verbose_name=_('branch'), on_delete=models.CASCADE, null=True)
    customer = models.ForeignKey(Customer,verbose_name=_('customer'), on_delete=models.CASCADE, null=True)  
    appointment_date = models.DateField(null=True)
    schedule_start = models.TimeField(null=True)
    schedule_end = models.TimeField(null=True)
    employee = models.ForeignKey(Employee,verbose_name=_('employee'), on_delete=models.CASCADE, null=True)
    emp_block = models.ForeignKey(EmployeeSchedules,on_delete=models.SET_NULL, null=True)
    duration = models.IntegerField(_("duration"),null=True)
    service = models.ManyToManyField(Service,verbose_name=_('services'), through="BookingService")
    status = models.BooleanField(_('status'),default=False)
    approval_status = models.CharField(
        _("approval status"),
        max_length=20,
        choices=APPROVAL_CHOICES,
        default=APPROVAL_PENDING,
        null=True,
        blank=True,
        db_index=True,
    )
    custom_name = models.CharField(_("custom name"), max_length=50, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)  

# migration done
class BookingService(models.Model):
    service = models.ForeignKey(Service, on_delete=models.SET_NULL,null=True)
    booking = models.ForeignKey(Bookings, on_delete=models.CASCADE,default=None)
    class Meta:
        db_table = "booking_booking_services" 


