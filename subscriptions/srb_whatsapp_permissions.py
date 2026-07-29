from functools import wraps

from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from global_permissions.models import GlobalPermission


PERMISSION_ACCESS = "srb_whatsapp_access"
PERMISSION_AUTOMATION_CREATE = "srb_whatsapp_automation_create"
PERMISSION_AUTOMATION_CHANGE = "srb_whatsapp_automation_change"
PERMISSION_AUTOMATION_TOGGLE = "srb_whatsapp_automation_toggle"
PERMISSION_AUTOMATION_TEST = "srb_whatsapp_automation_test"
PERMISSION_MANUAL_SEND = "srb_whatsapp_manual_send"
PERMISSION_BULK_SEND = "srb_whatsapp_bulk_send"
PERMISSION_TEMPLATE_CREATE = "srb_whatsapp_template_create"
PERMISSION_TEMPLATE_CHANGE = "srb_whatsapp_template_change"
PERMISSION_LOGS_NOTIFICATIONS = "srb_whatsapp_notification_logs"
PERMISSION_LOGS_MESSAGES = "srb_whatsapp_message_logs"
PERMISSION_SETTINGS = "srb_whatsapp_settings"

ALL_SRB_WHATSAPP_PERMISSIONS = [
    (PERMISSION_ACCESS, "عرض قسم واتساب SRB"),
    (PERMISSION_AUTOMATION_CREATE, "إنشاء إشعار واتساب SRB"),
    (PERMISSION_AUTOMATION_CHANGE, "تعديل إشعار واتساب SRB"),
    (PERMISSION_AUTOMATION_TOGGLE, "تفعيل وإيقاف إشعار واتساب SRB"),
    (PERMISSION_AUTOMATION_TEST, "إرسال إشعار واتساب SRB تجريبي"),
    (PERMISSION_MANUAL_SEND, "إرسال رسالة واتساب SRB يدوية"),
    (PERMISSION_BULK_SEND, "إرسال رسائل واتساب SRB جماعية"),
    (PERMISSION_TEMPLATE_CREATE, "إنشاء قالب واتساب SRB"),
    (PERMISSION_TEMPLATE_CHANGE, "تعديل قالب واتساب SRB"),
    (PERMISSION_LOGS_NOTIFICATIONS, "عرض سجلات إشعارات واتساب SRB"),
    (PERMISSION_LOGS_MESSAGES, "عرض سجلات رسائل واتساب SRB"),
    (PERMISSION_SETTINGS, "تعديل إعدادات واتساب SRB"),
]


def user_has_srb_whatsapp_permission(user, codename):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_admin:
        return True
    if user.groups.filter(name="support").exists():
        return True
    return GlobalPermission.objects.filter(user=user, codename=codename).exists()


def srb_whatsapp_permission_required(codename):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("/members/login_user/")
            if not user_has_srb_whatsapp_permission(request.user, codename):
                return HttpResponseForbidden("You do not have permission to access SRB WhatsApp.")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
