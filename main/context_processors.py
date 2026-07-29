from datetime import date
from django.conf import settings
from .models import Branch
from tenants.models import Salon
from subscriptions.features import current_salon, plan_feature_context
from subscriptions.notification_service import notification_context


def current_subscription_status(request):
    branch_id = request.session.get("branch_id")
    if not branch_id:
        return {"current_subscription_status": None}

    try:
        branch = Branch.objects.only("date_from", "date_to").get(id=branch_id)
    except Exception:
        return {"current_subscription_status": None}

    if not branch.date_to:
        return {"current_subscription_status": None}

    today = date.today()
    remaining_days = max((branch.date_to - today).days, 0)

    if branch.date_from and branch.date_to > branch.date_from:
        subscription_days = max((branch.date_to - branch.date_from).days, 1)
        percent = int(remaining_days / subscription_days * 100)
        percent = min(100, max(1, percent))
    else:
        percent = 100 if remaining_days > 0 else 1

    if remaining_days == 0:
        color_class = "bg-danger"
    elif percent >= 70:
        color_class = "bg-success"
    elif percent >= 40:
        color_class = "bg-info"
    elif percent >= 20:
        color_class = "bg-warning"
    else:
        color_class = "bg-danger"

    return {
        "current_subscription_status": {
            "remaining_days": remaining_days,
            "percent": percent,
            "color_class": color_class,
        }
    }


def current_salon_brand(request):
    salon = getattr(request, "tenant", None)
    salon_id = request.session.get("salon")

    if not salon and salon_id:
        try:
            salon = Salon.objects.only("name", "logo").get(id=salon_id)
        except Exception:
            salon = None

    if not salon and getattr(request, "user", None) and request.user.is_authenticated:
        salon = getattr(request.user, "user_salon", None)

    logo_url = ""

    if salon and salon.logo:
        try:
            logo_url = salon.logo.url
        except Exception:
            logo_url = ""

    return {
        "current_salon_logo_url": logo_url or request.session.get("salon_logo", ""),
        "current_salon_name": getattr(salon, "name", "") or request.session.get("salon_name", ""),
    }


def current_notifications(request):
    return notification_context(request)


def current_plan_features(request):
    user = getattr(request, "user", None)
    user_groups = set()
    if user and getattr(user, "is_authenticated", False):
        user_groups = set(user.groups.values_list("name", flat=True))

    tenant = getattr(request, "tenant", None)
    schema_name = getattr(tenant, "schema_name", "")
    path = getattr(request, "path", "")
    is_support_user = bool(
        user
        and getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or "support" in user_groups
            or "admin" in user_groups
            or (schema_name == "public" and path.startswith("/subscriptions/"))
            or path.startswith("/members/subscriptions/")
        )
    )
    context = plan_feature_context(current_salon(request))
    context.update({
        "is_support_user": is_support_user,
        "is_salon_user": not is_support_user,
        "whatsapp_business_visible": getattr(
            settings, "WHATSAPP_BUSINESS_VISIBLE", False
        ),
    })
    return context
