from django.contrib import admin

from members.models import CustomUser
from .models import *
from tenants.models import Salon

# Register your models here.
# admin.site.register(CustomUser)

class BranchAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name","location")}  # new

admin.site.register(Image)
admin.site.register(Salon)
admin.site.register(Branch,BranchAdmin)
admin.site.register(Customer)
admin.site.register(Product)
admin.site.register(Service)
admin.site.register(Provider)
admin.site.register(Purchase)
admin.site.register(IncidentalPurchase)
admin.site.register(Employee)
admin.site.register(Commission)
admin.site.register(Order)
admin.site.register(NormalItem)
admin.site.register(NormalExpense)
admin.site.register(ServiceItem)
admin.site.register(ServiceExpense)
admin.site.register(Fee)
admin.site.register(FeeExpense)
admin.site.register(Asset)
admin.site.register(AssetExpense)














