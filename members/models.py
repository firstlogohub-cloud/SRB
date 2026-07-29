from django.db import models
# from main.models import *
from django.contrib.auth.models import AbstractUser, BaseUserManager, PermissionsMixin, Group
from django.utils.translation import ugettext as _
# Create your models here.


class CustomUserManager(BaseUserManager):
    def create_user(self, email, username, password=None):
        if not email:
            raise ValueError("user must have an email")
        if not username:
            raise ValueError("user must have a username")

        user = self.model(
            email = email,
            username = username
        )

        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, username, password):

        user = self.create_user(
            email = email,
            username = username,
            password = password,
        )

        user.is_admin = True
        user.is_staff = True
        user.is_superuser = True

        user.save(using=self._db)
        return user

# migration done
class CustomUser(AbstractUser,PermissionsMixin):
    # Required user model fields
    email = models.EmailField(verbose_name="email",max_length=254, unique=True)
    username = models.CharField(max_length=50, unique=True)
    phone = models.CharField(max_length=20, unique=True,null=True)
    date_joined = models.DateTimeField(verbose_name="date joined",auto_now_add=True)
    last_login = models.DateTimeField(verbose_name="last login",auto_now=True)
    is_admin = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    # Custom fields
    cashier_cash = models.DecimalField(_("cashier_cash"), max_digits=50, decimal_places=4,default=0)
    user_salon = models.ForeignKey("tenants.Salon", on_delete=models.SET_NULL, null=True, related_name="Salon")
    branch_ids = models.JSONField(default=list, blank=True, null=True,
                                 help_text="List of branch IDs (per-tenant) user can access.")
    # branch = models.ManyToManyField("main.Branch")
    # group = models.ManyToManyField(Group)


    objects = CustomUserManager()
    def __str__(self):
        return self.username

    def has_perm(self, perm, obj=None):
        return self.is_admin

    def has_module_perms(self, app_label):
        return True

# migration done
class Package(models.Model):
    ACCESS_BASIC = "basic"
    ACCESS_PREMIUM = "premium"
    ACCESS_CHOICES = [
        (ACCESS_BASIC, _("Basic")),
        (ACCESS_PREMIUM, _("Premium")),
    ]

    name = models.CharField(max_length=60)
    name_en = models.CharField(max_length=80, blank=True, null=True)
    days = models.IntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    plan_code = models.CharField(max_length=40, blank=True, null=True)
    access_level = models.CharField(max_length=20, choices=ACCESS_CHOICES, default=ACCESS_BASIC, null=True, blank=True)
    secondary_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, null=True, blank=True)
    short_description = models.CharField(max_length=220, blank=True, null=True)
    short_description_en = models.CharField(max_length=220, blank=True, null=True)
    badge_text = models.CharField(max_length=80, blank=True, null=True)
    badge_text_en = models.CharField(max_length=80, blank=True, null=True)
    features = models.TextField(blank=True, null=True)
    features_en = models.TextField(blank=True, null=True)
    cta_label = models.CharField(max_length=60, blank=True, null=True)
    cta_label_en = models.CharField(max_length=60, blank=True, null=True)
    show_on_picker = models.BooleanField(default=True, null=True, blank=True)
    is_featured = models.BooleanField(default=False, null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0, null=True, blank=True)

    class Meta:
        ordering = ["sort_order", "price", "name"]

    def __str__(self):
        return self.name

    @property
    def picker_code(self):
        return self.plan_code or f"package-{self.pk}"

    @property
    def secondary_display_price(self):
        return self.secondary_price or self.price





