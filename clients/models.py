from django.db import models

# Create your models here.
# customers/models.py
from django.db import models
from django_tenants.models import DomainMixin

class Domain(DomainMixin):
    
    """
    DomainMixin provides: domain, tenant (FK to Tenant model), is_primary.
    """
    pass
