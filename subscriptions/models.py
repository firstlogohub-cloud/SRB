from django.db import models
from tenants.models import Salon
from members.models import CustomUser,Package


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
    subscription = models.ForeignKey(Subscription, on_delete=models.CASCADE,null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    branch_id = models.IntegerField(null=True, db_index=True)
    support = models.ForeignKey(CustomUser, on_delete=models.CASCADE,null=True)
    created_at = models.DateTimeField(null=True,auto_now_add=True)

