from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser

class CustomUserAdmin(UserAdmin):
    readonly_fields = ["date_joined", "last_login"]
    fieldsets = (
        (None, {
            'fields': ('first_name', 'last_name','email', 'username', 'salon', 'branch','groups','password')}
        ),
    )

admin.site.register(CustomUser, CustomUserAdmin)
# Register your models here.
