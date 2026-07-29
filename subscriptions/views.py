from decimal import Decimal, ROUND_HALF_UP
import uuid
from pathlib import Path
from django.shortcuts import render
from django.shortcuts import render, redirect
from main.fatoora import Fatoora
from main.models import Branch
from django.core.files.storage import FileSystemStorage
from django.core import signing
from members.models import CustomUser
from subscriptions.forms import PackageForm, SRBWhatsAppConfigForm, SRBWhatsAppNotificationForm, SRBWhatsAppTemplateForm
from members.models import Package
# from subscriptions.models import subscriptionPackage
from subscriptions.utils import *
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import Group
from django.contrib import messages
from django.utils.translation import get_language
from django.utils.translation import ugettext as _
from django.utils import timezone
from django.db.models import F,Q
from main.forms import CreateUserForm
from main.decorators import allowed_users
from django.contrib.auth.decorators import login_required
import datetime
import random
import re
import requests
from django.http import HttpResponseRedirect, JsonResponse
from django.core.exceptions import ObjectDoesNotExist
from django.conf import settings
from django.http import HttpResponseRedirect
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.contrib.auth import login
from django.core import signing
from django.utils.http import url_has_allowed_host_and_scheme
from tenants.models import Salon
from django.utils.text import slugify
from django.utils.text import get_valid_filename
from django_tenants.utils import schema_context
from clients.models import Domain
from django.db import connection, transaction
from unidecode import unidecode
from django_tenants.utils import schema_context, get_tenant_model
from subscriptions.models import Notification, Payments, Subscription
from subscriptions.models import SRBWhatsAppConfig, SRBWhatsAppNotificationLog, SRBWhatsAppTemplate
from subscriptions.srb_whatsapp import (
    SRBWhatsAppError,
    create_new_subscription_notification_log,
    create_srb_notification_logs,
    get_active_srb_template,
    get_srb_whatsapp_config,
)
from subscriptions.tasks import send_srb_whatsapp_notification_task
from redis import Redis
from rq import Queue

KSA_VAT = getattr(settings, "KSA_VAT", 15)
TRIAL_DAYS = 7

SALON_PHONE_OTP_SESSION_KEY = "new_salon_phone_otp"
SALON_PHONE_OTP_TTL_SECONDS = 10 * 60
SALON_PHONE_OTP_MAX_ATTEMPTS = 5


def is_local_request(request):
    host = request.get_host().split(":")[0].strip("[]").lower()
    local_suffix = getattr(settings, "LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
    return (
        host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", local_suffix}
        or host.endswith(".localhost")
        or host.endswith(f".{local_suffix}")
    )


def is_tunnel_request(request):
    host = request.get_host().split(":")[0].strip("[]").lower()
    suffixes = getattr(
        settings,
        "LOCAL_TUNNEL_HOST_SUFFIXES",
        (".ngrok-free.dev", ".ngrok.io"),
    )
    return any(host.endswith(suffix) for suffix in suffixes)


def tunnel_absolute_uri(request, path):
    scheme = request.META.get("HTTP_X_FORWARDED_PROTO") or request.scheme
    host = request.get_host()
    return f"{scheme}://{host}{path}"


def ensure_local_tenant_domain(tenant, local_domain):
    existing = Domain.objects.filter(domain=local_domain).first()
    if existing:
        if existing.tenant_id != tenant.id:
            existing.tenant = tenant
            existing.save(update_fields=["tenant"])
        return existing
    return Domain.objects.create(domain=local_domain, tenant=tenant, is_primary=False)


def tenant_dashboard_redirect(request, tenant, user):
    if is_tunnel_request(request):
        ensure_local_tenant_domain(tenant, request.get_host().split(":")[0].lower())
        token = signing.dumps({"user_id": user.id}, salt="local-login-as")
        return redirect(
            tunnel_absolute_uri(request, f"/members/local-login-as/{token}/?next=/branches_list/")
        )

    if is_local_request(request):
        suffix = getattr(settings, "LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
        host = request.get_host()
        port = host.rsplit(":", 1)[1] if ":" in host else ""
        port_part = f":{port}" if port else ""
        ensure_local_tenant_domain(tenant, f"{tenant.schema_name}.{suffix}")
        token = signing.dumps({"user_id": user.id}, salt="local-login-as")
        return redirect(
            f"http://{tenant.schema_name}.{suffix}{port_part}/members/local-login-as/{token}/?next=/branches_list/"
        )

    base_domain = getattr(settings, "BASE_DOMAIN", "app.srbapp.com")
    scheme = "https" if getattr(settings, "IS_PRODUCTION", True) else request.scheme
    return redirect(f"{scheme}://{tenant.schema_name}.{base_domain}/branches_list/")


def first_public_package():
    return Package.objects.filter(show_on_picker=True).order_by("sort_order", "price", "name").first()


def selected_public_package(request):
    package_id = (
        request.POST.get("package_id")
        or request.GET.get("package_id")
        or request.session.get("selected_package_id")
        or request.session.get("public_selected_package_id")
    )
    if str(package_id or "").isdigit():
        package = Package.objects.filter(id=package_id, show_on_picker=True).first()
        if package:
            request.session["selected_package_id"] = package.id
            request.session["public_selected_package_id"] = package.id
            request.session.modified = True
        return package
    return None


def selected_subscription_type(request):
    subscription_type = (
        request.POST.get("subscription_type")
        or request.GET.get("subscription_type")
        or request.session.get("subscription_type")
        or request.session.get("public_subscription_type")
        or Salon.SUBSCRIPTION_MONTHLY
    )
    if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
        return Salon.SUBSCRIPTION_MONTHLY
    request.session["subscription_type"] = subscription_type
    request.session["public_subscription_type"] = subscription_type
    request.session.modified = True
    return subscription_type


def save_uploaded_media_file(uploaded_file, folder):
    original_name = get_valid_filename(Path(uploaded_file.name).name)
    suffix = Path(original_name).suffix.lower()
    filename = f"{uuid.uuid4().hex}{suffix}" if suffix else uuid.uuid4().hex
    storage = FileSystemStorage(location=Path(settings.MEDIA_ROOT) / folder)
    return storage.save(filename, uploaded_file)
# Create your views here.
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])


def dashboard(request):
    TenantModel = get_tenant_model()

    all_branches = []

    # Loop through all tenants
    for tenant in TenantModel.objects.exclude(schema_name="public"):
        with schema_context(tenant.schema_name):
            if "main_branch" not in connection.introspection.table_names():
                continue
            branches = list(
                Branch.objects.annotate(
                    salon_name=F('salon__name'),
                    salon_uid=F('salon__id'),
                    salon_phone=F('salon__phone')
                )
                .order_by('-id')
                .values(
                    'id', 'name', 'date_from', 'date_to', 'slug',
                    'salon_name', 'salon_uid', 'salon_phone'
                )
            )
            all_branches.extend(branches)

    all_branches = sorted(all_branches, key=lambda b: b['id'], reverse=True)

    with schema_context("public"):
        subscriptions = list(
            Subscription.objects.select_related("salon", "support", "package")
            .order_by('-created_at')
        )

    context = {
        'branches': all_branches,
        'subscriptions': subscriptions,
    }

    return render(request, 'subscriptions/view/index.html', context)


# Method to add subscription
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def add_subscription(request):
    selected_package = selected_public_package(request)
    subscription_type = selected_subscription_type(request)
    if request.method == "POST":
        if not selected_package:
            messages.error(request, _("Please choose a package first."))
            return redirect("choose_subscription_plan")

        full_name = (request.POST.get("full_name") or "").strip()
        salon_name = (request.POST.get("salon_name") or "").strip()
        password1 = request.POST.get("password1") or ""
        password2 = request.POST.get("password2") or ""
        full_phone = build_salon_phone(request.POST.get("phone_country_code"), request.POST.get("phone"))

        if not full_name or len(full_name.split()) < 2:
            messages.error(request, _("Please enter the customer's full name."))
            return redirect("add_subscription")
        if not salon_name:
            messages.error(request, _("Please enter the salon name."))
            return redirect("add_subscription")
        if len(password1) < 8:
            messages.error(request, _("Password must be at least 8 characters."))
            return redirect("add_subscription")
        if password1 != password2:
            messages.error(request, _("Password confirmation does not match."))
            return redirect("add_subscription")
        if Salon.objects.filter(phone=full_phone).exists() or CustomUser.objects.filter(phone=full_phone).exists():
            messages.error(request, _("phone is already existing"))
            return redirect("add_subscription")
        if not salon_phone_is_verified(request, full_phone):
            messages.error(request, _("Please verify the phone number before continuing."))
            return redirect("add_subscription")

        trial_start = datetime.date.today()
        trial_end = trial_start + datetime.timedelta(days=TRIAL_DAYS)
        first_name, last_name = (full_name.split(" ", 1) + [""])[:2]

        with transaction.atomic():
            salon = Salon()
            salon.name = salon_name
            salon.tax_status = False
            salon.demo = True
            salon.tax_number = ""
            salon.phone = full_phone
            salon.subscription_plan = selected_package.access_level
            salon.subscription_type = subscription_type
            salon.trial_days = TRIAL_DAYS
            salon.crm_enabled = selected_package.access_level == Salon.PLAN_PREMIUM
            salon.booking_enabled = selected_package.access_level == Salon.PLAN_PREMIUM
            salon.schema_name = "temp_schema"
            salon.save()
            salon.schema_name = f"salon{salon.id}"
            salon.save()

            base_domain = getattr(settings, "BASE_DOMAIN", "localhost")
            Domain.objects.create(domain=f"salon{salon.id}.{base_domain}", tenant=salon, is_primary=True)
            seed_service_images_for_tenant(salon.schema_name)

            user = CustomUser()
            user.first_name = first_name
            user.last_name = last_name
            user.email = f"{full_phone}@srb.local"
            user.username = full_phone
            user.phone = full_phone
            user.user_salon = salon
            user.branch_ids = []
            user.set_password(password1)
            user.save()
            Group.objects.get(name="salon manager").user_set.add(user)

            with schema_context(salon.schema_name):
                branch = Branch()
                branch.name = salon_name
                branch.salon = salon
                branch.location = ""
                branch.gender_type = Branch.MALE
                branch.slug = f"{salon.schema_name}-{slugify(salon_name) or salon.schema_name}".lower()
                branch.booking_status = bool(salon.has_booking_access)
                branch.date_from = trial_start
                branch.date_to = trial_end
                branch.status = True
                branch.save()

            user.branch_ids = [branch.id]
            user.save(update_fields=["branch_ids"])

            subscription = Subscription.objects.create(
                salon=salon,
                branch_id=branch.id,
                date_from=trial_start,
                date_to=trial_end,
                price=selected_package.secondary_display_price if subscription_type == Salon.SUBSCRIPTION_SECONDARY else selected_package.price,
                paid=0,
                tax=0,
                total=selected_package.secondary_display_price if subscription_type == Salon.SUBSCRIPTION_SECONDARY else selected_package.price,
                package=selected_package,
                support=request.user,
            )

        request.session.pop(SALON_PHONE_OTP_SESSION_KEY, None)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, _("Your 7-day free trial has started."))
        return tenant_dashboard_redirect(request, salon, user)

    if not selected_package:
        return render(request, 'subscriptions/choose_plan.html', {'plan_items': build_package_picker_items()})

    return render(
        request,
        "subscriptions/add/trial_signup_dashboard.html",
        {
            "selected_package": selected_package,
            "selected_subscription_type": subscription_type,
            "selected_package_display": package_display_data(selected_package),
            "trial_days": TRIAL_DAYS,
        },
    )


def add_subscription_legacy(request):
    subscription_plan = request.GET.get('subscription_plan') or request.session.get('subscription_plan') or ''
    subscription_type = request.GET.get('subscription_type') or request.session.get('subscription_type') or Salon.SUBSCRIPTION_MONTHLY
    package_id = request.GET.get('package_id') or request.session.get('selected_package_id') or ''
    valid_plans = {Salon.PLAN_BASIC, Salon.PLAN_PREMIUM}
    valid_types = {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}
    if subscription_plan not in valid_plans:
        subscription_plan = ''
    if subscription_type not in valid_types:
        subscription_type = Salon.SUBSCRIPTION_MONTHLY
    selected_package = Package.objects.filter(id=package_id).first() if str(package_id).isdigit() else None
    if selected_package:
        subscription_plan = selected_package.access_level
    if subscription_plan:
        request.session['subscription_plan'] = subscription_plan
        request.session['subscription_type'] = subscription_type
    if selected_package:
        request.session['selected_package_id'] = selected_package.id

    context = {
        'salons' : Salon.objects.values_list('id', 'name'),
        'selected_subscription_plan': subscription_plan,
        'selected_subscription_type': subscription_type,
        'selected_package': selected_package,
        'selected_package_display': package_display_data(selected_package) if selected_package else None,
        'subscription_progress_step': 2 if subscription_plan else 1,
    }
    return render(request, 'subscriptions/add/index.html',context)


def package_display_data(package):
    language = get_language() or ""
    use_english = language.startswith("en")
    if use_english:
        name = package.name_en or _("Custom Package")
        badge = package.badge_text_en or name
        description = package.short_description_en or ""
        cta = package.cta_label_en or _("Subscribe")
        features_source = package.features_en or ""
    else:
        name = package.name or package.name_en
        badge = package.badge_text or name
        description = package.short_description or package.short_description_en
        cta = package.cta_label or _("Subscribe")
        features_source = package.features or package.features_en
    features = [line.strip() for line in (features_source or "").splitlines() if line.strip()]
    return {
        "name": name,
        "badge": badge,
        "description": description,
        "cta": cta,
        "features": features,
    }


def build_package_picker_items():
    packages = Package.objects.filter(show_on_picker=True).order_by("sort_order", "price", "name")
    items = []
    for package in packages:
        display = package_display_data(package)
        items.append({
            "package": package,
            "features": display["features"],
            "display": display,
            "monthly_price": package.price,
            "secondary_price": package.secondary_display_price,
            "plan_code": package.picker_code,
            "access_level": package.access_level,
        })
    return items


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def choose_subscription_plan(request):
    plan_items = build_package_picker_items()
    return render(request, 'subscriptions/choose_plan.html', {'plan_items': plan_items})


def choose_subscription_plan_legacy(request):
    plan_items = build_package_picker_items()
    return render(request, 'subscriptions/choose_plan.html', {'plan_items': plan_items})


def public_subscription_plans(request):
    plan_items = build_package_picker_items()
    return render(request, "subscriptions/public/plans.html", {"plan_items": plan_items})


def public_subscription_start(request):
    return public_trial_signup(request)


def public_trial_signup(request):
    selected_package = selected_public_package(request)
    subscription_type = selected_subscription_type(request)
    if request.method == "POST":
        if not selected_package:
            messages.error(request, _("Please choose a package first."))
            return redirect("public_subscription_plans")

        full_name = (request.POST.get("full_name") or "").strip()
        salon_name = (request.POST.get("salon_name") or "").strip()
        password1 = request.POST.get("password1") or ""
        password2 = request.POST.get("password2") or ""
        full_phone = build_salon_phone(request.POST.get("phone_country_code"), request.POST.get("phone"))

        if not full_name or len(full_name.split()) < 2:
            messages.error(request, _("Please enter your full name."))
            return redirect("public_subscription_plans")
        if not salon_name:
            messages.error(request, _("Please enter the salon name."))
            return redirect("public_subscription_plans")
        if len(password1) < 8:
            messages.error(request, _("Password must be at least 8 characters."))
            return redirect("public_subscription_plans")
        if password1 != password2:
            messages.error(request, _("Password confirmation does not match."))
            return redirect("public_subscription_plans")
        if Salon.objects.filter(phone=full_phone).exists() or CustomUser.objects.filter(phone=full_phone).exists():
            messages.error(request, _("phone is already existing"))
            return redirect("public_subscription_plans")
        if not salon_phone_is_verified(request, full_phone):
            messages.error(request, _("Please verify the phone number before continuing."))
            return redirect("public_subscription_plans")

        trial_start = datetime.date.today()
        trial_end = trial_start + datetime.timedelta(days=TRIAL_DAYS)
        first_name, last_name = (full_name.split(" ", 1) + [""])[:2]

        with transaction.atomic():
            salon = Salon()
            salon.name = salon_name
            salon.tax_status = False
            salon.demo = True
            salon.tax_number = ""
            salon.phone = full_phone
            salon.subscription_plan = selected_package.access_level
            salon.subscription_type = subscription_type
            salon.trial_days = TRIAL_DAYS
            salon.crm_enabled = selected_package.access_level == Salon.PLAN_PREMIUM
            salon.booking_enabled = selected_package.access_level == Salon.PLAN_PREMIUM
            salon.schema_name = "temp_schema"
            salon.save()
            salon.schema_name = f"salon{salon.id}"
            salon.save()

            base_domain = getattr(settings, "BASE_DOMAIN", "localhost")
            Domain.objects.create(domain=f"salon{salon.id}.{base_domain}", tenant=salon, is_primary=True)
            seed_service_images_for_tenant(salon.schema_name)

            user = CustomUser()
            user.first_name = first_name
            user.last_name = last_name
            user.email = f"{full_phone}@srb.local"
            user.username = full_phone
            user.phone = full_phone
            user.user_salon = salon
            user.branch_ids = []
            user.set_password(password1)
            user.save()
            Group.objects.get(name="salon manager").user_set.add(user)

            with schema_context(salon.schema_name):
                branch = Branch()
                branch.name = salon_name
                branch.salon = salon
                branch.location = ""
                branch.gender_type = Branch.MALE
                branch.slug = f"{salon.schema_name}-{slugify(salon_name) or salon.schema_name}".lower()
                branch.booking_status = bool(salon.has_booking_access)
                branch.date_from = trial_start
                branch.date_to = trial_end
                branch.status = True
                branch.save()

            user.branch_ids = [branch.id]
            user.save(update_fields=["branch_ids"])

            Subscription.objects.create(
                salon=salon,
                branch_id=branch.id,
                date_from=trial_start,
                date_to=trial_end,
                price=selected_package.secondary_display_price if subscription_type == Salon.SUBSCRIPTION_SECONDARY else selected_package.price,
                paid=0,
                tax=0,
                total=selected_package.secondary_display_price if subscription_type == Salon.SUBSCRIPTION_SECONDARY else selected_package.price,
                package=selected_package,
            )

        request.session.pop(SALON_PHONE_OTP_SESSION_KEY, None)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, _("Your 7-day free trial has started."))
        return tenant_dashboard_redirect(request, salon, user)

    if not selected_package:
        return redirect("public_subscription_plans")

    return render(
        request,
        "subscriptions/public/trial_signup.html",
        {
            "selected_package": selected_package,
            "selected_subscription_type": subscription_type,
            "selected_package_display": package_display_data(selected_package),
            "trial_days": TRIAL_DAYS,
        },
    )


def public_subscription_start_legacy(request):
    subscription_type = request.GET.get("subscription_type") or Salon.SUBSCRIPTION_MONTHLY
    package_id = request.GET.get("package_id") or request.session.get("public_selected_package_id")
    selected_package = Package.objects.filter(id=package_id, show_on_picker=True).first() if str(package_id or "").isdigit() else None
    if not selected_package:
        return redirect("public_subscription_plans")
    if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
        subscription_type = Salon.SUBSCRIPTION_MONTHLY

    request.session["public_selected_package_id"] = selected_package.id
    request.session["public_subscription_type"] = subscription_type

    return render(
        request,
        "subscriptions/public/start.html",
        {
            "selected_package": selected_package,
            "selected_subscription_plan": selected_package.access_level,
            "selected_subscription_type": subscription_type,
            "selected_package_display": package_display_data(selected_package),
            "salons": Salon.objects.order_by("name").values_list("id", "name"),
            "subscription_progress_step": 2,
        },
    )


@require_POST
def public_existing_salon_select(request):
    package_id = request.POST.get("package_id") or request.session.get("public_selected_package_id")
    selected_package = Package.objects.filter(id=package_id, show_on_picker=True).first() if str(package_id or "").isdigit() else None
    salon = Salon.objects.filter(id=request.POST.get("salon_id")).first()
    if not selected_package or not salon:
        messages.error(request, _("Please choose a package and salon."))
        return redirect("public_subscription_start")

    subscription_type = request.POST.get("subscription_type") or request.session.get("public_subscription_type") or Salon.SUBSCRIPTION_MONTHLY
    if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
        subscription_type = Salon.SUBSCRIPTION_MONTHLY

    request.session["sub_salon"] = salon.id
    request.session["existing_salon"] = True
    request.session["subscription_plan"] = selected_package.access_level
    request.session["subscription_type"] = subscription_type
    request.session["selected_package_id"] = selected_package.id
    request.session["public_selected_package_id"] = selected_package.id
    request.session["public_subscription_type"] = subscription_type
    return redirect("public_subscription_branch")


def public_subscription_branch(request):
    salon_id = request.session.get("sub_salon")
    if not salon_id:
        return redirect("public_subscription_start")

    salon = Salon.objects.get(id=salon_id)
    if request.method == "POST":
        subscription_plan = request.session.get("subscription_plan")
        subscription_type = request.session.get("subscription_type")
        if subscription_plan in {Salon.PLAN_BASIC, Salon.PLAN_PREMIUM}:
            salon.subscription_plan = subscription_plan
            salon.subscription_type = (
                subscription_type
                if subscription_type in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}
                else Salon.SUBSCRIPTION_MONTHLY
            )
            salon.trial_days = 7
            salon.crm_enabled = subscription_plan == Salon.PLAN_PREMIUM
            salon.booking_enabled = subscription_plan == Salon.PLAN_PREMIUM
            salon.save(update_fields=[
                "subscription_plan",
                "subscription_type",
                "trial_days",
                "crm_enabled",
                "booking_enabled",
            ])

        with schema_context(salon.schema_name):
            branch = Branch()
            branch.name = request.POST.get("name")
            branch.salon = salon
            branch.location = request.POST.get("location")
            branch.booking_status = bool(salon.has_booking_access and request.POST.get("booking_enabled"))
            branch.description = request.POST.get("description")
            branch.gender_type = request.POST.get("gender")
            branch.lat = request.POST.get("latitude") or "24.7136"
            branch.longt = request.POST.get("longitude") or "46.6753"
            branch.date_from = datetime.date.today()
            branch.date_to = branch.date_from + datetime.timedelta(days=salon.trial_days or 7)
            raw_slug = request.POST.get("slug") or branch.name or salon.schema_name
            branch.slug = f"{salon.schema_name.lower()}-{slugify(raw_slug)}".lower()
            if request.FILES.get("banner"):
                file = save_uploaded_media_file(request.FILES["banner"], "banners")
                branch.banner = "banners/" + file
            branch.save()

            request.session["sub_branch"] = branch.id
            request.session["sub_branch_slug"] = branch.slug

        return redirect("public_add_manager")

    return render(
        request,
        "subscriptions/public/branch.html",
        {
            "salon": salon,
            "selected_package": Package.objects.filter(id=request.session.get("selected_package_id")).first(),
        },
    )


def public_add_manager(request):
    if not request.session.get("sub_salon") or not request.session.get("sub_branch"):
        return redirect("public_subscription_branch")

    if request.method == "POST":
        response = validate_sub_users(request)
        if not response["flag"]:
            messages.error(request, response["msg"])
            return redirect("public_add_manager")

        user = CustomUser()
        user.password = make_password(request.POST["password"].strip())
        user.first_name = request.POST.get("first_name")
        user.last_name = request.POST.get("last_name")
        user.email = request.POST.get("email")
        user.username = request.POST.get("phone")
        user.phone = request.POST.get("phone")
        user.user_salon_id = request.session.get("sub_salon")
        user.branch_ids = [request.session.get("sub_branch")]
        user.save()
        Group.objects.get(name="salon manager").user_set.add(user)
        request.session["public_manager_username"] = user.username
        return redirect("public_add_cashier")

    return render(request, "subscriptions/public/user.html", {"role": "manager"})


def public_add_cashier(request):
    if not request.session.get("sub_salon") or not request.session.get("sub_branch"):
        return redirect("public_subscription_branch")

    if request.method == "POST":
        response = validate_sub_users(request)
        if not response["flag"]:
            messages.error(request, response["msg"])
            return redirect("public_add_cashier")

        user = CustomUser()
        user.password = make_password(request.POST["password"].strip())
        user.first_name = request.POST.get("first_name")
        user.last_name = request.POST.get("last_name")
        user.email = request.POST.get("email")
        user.username = request.POST.get("phone")
        user.phone = request.POST.get("phone")
        user.user_salon_id = request.session.get("sub_salon")
        user.branch_ids = [request.session.get("sub_branch")]
        user.save()
        Group.objects.get(name="cashier").user_set.add(user)
        return redirect("public_subscription_dates")

    return render(request, "subscriptions/public/user.html", {"role": "cashier"})


def public_subscription_dates(request):
    if not request.session.get("sub_salon") or not request.session.get("sub_branch"):
        return redirect("public_subscription_start")

    selected_package_id = request.session.get("selected_package_id") or request.session.get("public_selected_package_id")
    if request.method == "POST":
        package = Package.objects.get(id=request.POST.get("plan"))
        date_from = request.POST.get("date_from")
        sd = datetime.datetime.strptime(date_from, "%Y-%m-%d").date()
        branch_slug = request.session.get("sub_branch_slug")
        salon = Salon.objects.get(id=request.session.get("sub_salon"))
        trial_days = salon.trial_days or 7
        date_to = sd + datetime.timedelta(days=trial_days)

        with schema_context(salon.schema_name):
            tenant_branch = Branch.objects.get(slug=branch_slug)
            tenant_branch.date_from = sd
            tenant_branch.date_to = date_to
            tenant_branch.status = 1
            tenant_branch.save()

        with schema_context("public"):
            subscription_id = create_subscription(request, package, date_to)
            create_payment(request, tenant_branch.id, subscription_id)

        login_path = "/members/login_user/"
        removeSessions(request)
        messages.success(request, _("Subscription created. Please login with the manager account."))
        return redirect(login_path)

    plans = Package.objects.filter(id=selected_package_id) if selected_package_id else Package.objects.filter(show_on_picker=True)
    plan_items = []
    for package in plans:
        plan_items.append({
            "package": package,
            "display": package_display_data(package),
        })

    return render(
        request,
        "subscriptions/public/dates.html",
        {
            "plan_items": plan_items,
            "tax_percent": KSA_VAT,
            "selected_package_id": selected_package_id,
        },
    )


@require_POST
def public_send_new_salon_phone_otp(request):
    return send_new_salon_phone_otp_response(request)


@require_POST
def public_verify_new_salon_phone_otp(request):
    return verify_new_salon_phone_otp_response(request)


def public_subscription_received(request):
    return render(request, "subscriptions/public/received.html")


def public_subscription_payment(request):
    selected_package = first_public_package()
    price = selected_package.price if selected_package else Decimal("0")
    tax_percent = Decimal(str(getattr(settings, "KSA_VAT", 15)))
    tax_amount = (price * tax_percent / Decimal("100")).quantize(Decimal("0.01"))
    total = price + tax_amount

    if request.method == "POST":
        method = request.POST.get("payment_method") or "bank_transfer"
        reference = (request.POST.get("reference") or "").strip()
        receipt_path = ""
        if request.FILES.get("receipt_file"):
            receipt_path = "subscription_receipts/" + save_uploaded_media_file(
                request.FILES["receipt_file"],
                "subscription_receipts",
            )
        Notification.objects.create(
            title=_("Payment request"),
            body=_("A customer sent a subscription payment request. Please review the payment details and receipt."),
            scope=Notification.SCOPE_SRB,
            notification_type=Notification.TYPE_FINANCE,
            priority=Notification.PRIORITY_INFO,
            metadata={
                "package_id": selected_package.id if selected_package else None,
                "payment_method": method,
                "reference": reference,
                "receipt_file": receipt_path,
                "card_brand": (request.POST.get("card_brand") or "").strip(),
                "card_last4": (request.POST.get("card_last4") or "").strip(),
                "gateway_phone": (request.POST.get("gateway_phone") or "").strip(),
                "amount": str(total),
                "source": "public_subscription_payment",
            },
        )
        current_language = get_language() or "ar"
        review_message = (
            "تم ارسال تأكيد الدفع. سيتم التأكد من تفاصيل التحويل من قبل فريق سرب والمتابعة خلال ايام للتفعيل."
            if current_language == "ar"
            else "Payment confirmation has been sent. The SRB team will verify the transfer details and follow up within a few days for activation."
        )
        messages.success(request, review_message)
        return redirect("public_subscription_payment")

    return render(
        request,
        "subscriptions/payment.html",
        {
            "branch": None,
            "subscription": None,
            "package": selected_package,
            "price": price,
            "tax_amount": tax_amount,
            "total": total,
            "tax_percent": tax_percent,
            "bank_name": getattr(settings, "SRB_BANK_NAME", "SRB Bank Account"),
            "bank_account_name": getattr(settings, "SRB_BANK_ACCOUNT_NAME", "SRB APP"),
            "bank_iban": getattr(settings, "SRB_BANK_IBAN", "SA00 0000 0000 0000 0000 0000"),
        },
    )


@require_POST
def public_existing_branch_request(request):
    package_id = request.POST.get("package_id") or request.session.get("public_selected_package_id")
    selected_package = Package.objects.filter(id=package_id, show_on_picker=True).first() if str(package_id or "").isdigit() else None
    salon = Salon.objects.filter(id=request.POST.get("salon_id")).first()
    branch_name = (request.POST.get("branch_name") or "").strip()
    contact_phone = (request.POST.get("contact_phone") or "").strip()
    if not selected_package or not salon or not branch_name or not contact_phone:
        messages.error(request, _("Please complete the required fields."))
        return redirect("public_subscription_start")

    Notification.objects.create(
        title=_("Branch subscription request"),
        body=_("A customer requested a new branch subscription."),
        scope=Notification.SCOPE_SRB,
        notification_type=Notification.TYPE_SUBSCRIPTION,
        priority=Notification.PRIORITY_INFO,
        salon=salon,
        metadata={
            "package_id": selected_package.id,
            "package_name": selected_package.name,
            "subscription_type": request.POST.get("subscription_type") or "",
            "branch_name": branch_name,
            "contact_phone": contact_phone,
        },
    )
    return redirect("public_subscription_received")


@require_POST
def public_new_salon(request):
    package_id = request.POST.get("package_id") or request.session.get("public_selected_package_id")
    selected_package = Package.objects.filter(id=package_id, show_on_picker=True).first() if str(package_id or "").isdigit() else None
    if not selected_package:
        messages.error(request, _("Please choose a package first."))
        return redirect("public_subscription_plans")

    full_phone = build_salon_phone(request.POST.get("phone_country_code"), request.POST.get("phone"))
    response = validate_salon(request)
    if not response["flag"]:
        messages.error(request, response["msg"])
        return redirect("public_subscription_start")
    if not salon_phone_is_verified(request, full_phone):
        messages.error(request, _("Please verify the phone number before continuing."))
        return redirect("public_subscription_start")
    if request.POST.get("tax_registered") == "yes" and not request.POST.get("tax_number"):
        messages.error(request, _("Please enter the tax number."))
        return redirect("public_subscription_start")

    subscription_type = request.POST.get("subscription_type") or request.session.get("public_subscription_type") or Salon.SUBSCRIPTION_MONTHLY
    if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
        subscription_type = Salon.SUBSCRIPTION_MONTHLY

    with transaction.atomic():
        salon = Salon()
        salon.name = request.POST.get("name")
        salon.tax_status = request.POST.get("tax_registered") == "yes"
        salon.demo = True
        salon.tax_number = request.POST.get("tax_number") if salon.tax_status else ""
        salon.phone = full_phone
        salon.subscription_plan = selected_package.access_level
        salon.subscription_type = subscription_type
        salon.trial_days = 7
        salon.crm_enabled = selected_package.access_level == Salon.PLAN_PREMIUM
        salon.booking_enabled = selected_package.access_level == Salon.PLAN_PREMIUM

        if request.FILES.get("logo"):
            filename = save_uploaded_media_file(request.FILES["logo"], "logos")
            salon.logo = "logos/" + filename

        salon.schema_name = "temp_schema"
        salon.save()
        salon.schema_name = f"salon{salon.id}"
        salon.save()

        base_domain = getattr(settings, "BASE_DOMAIN", "localhost")
        Domain.objects.create(domain=f"salon{salon.id}.{base_domain}", tenant=salon, is_primary=True)
        seed_service_images_for_tenant(salon.schema_name)

    request.session["public_created_salon_id"] = salon.id
    request.session["public_selected_package_id"] = selected_package.id
    request.session["public_subscription_type"] = subscription_type
    return redirect("public_subscription_branch")

# setting selected salon as current salon
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def existing_salon(request,id):
    subscription_plan = request.GET.get('subscription_plan')
    subscription_type = request.GET.get('subscription_type')
    package_id = request.GET.get('package_id')
    valid_plans = {Salon.PLAN_BASIC, Salon.PLAN_PREMIUM}
    valid_types = {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}
    selected_package = Package.objects.filter(id=package_id).first() if str(package_id or "").isdigit() else None
    if selected_package:
        subscription_plan = selected_package.access_level

    if subscription_plan in valid_plans and subscription_type in valid_types:
        request.session['subscription_plan'] = subscription_plan
        request.session['subscription_type'] = subscription_type
    if selected_package:
        request.session['selected_package_id'] = selected_package.id

    request.session['sub_salon'] = id
    request.session['existing_salon'] = True
    return redirect("subscription_branch")

#
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
@transaction.atomic
def add_manager(request):
    if request.method == 'POST':
        response = validate_sub_users(request)
        if not response['flag']:
            messages.error(request, response['msg'])
            return redirect('add_manager')

        user = CustomUser()
        user.password = make_password(request.POST['password'].strip())
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        user.email = request.POST.get('email')
        user.username = request.POST.get('phone')
        user.phone = request.POST.get('phone')
        user.user_salon_id = request.session.get('sub_salon')
        user.branch_ids = []  # initialize list
        user.save()

        # Assign group
        with schema_context('public'):
            my_group = Group.objects.get(name='salon manager')
            my_group.user_set.add(user)

        # Assign branch
        branch_id = request.session.get('sub_branch')
        if branch_id:
            user.branch_ids.append(branch_id)
            user.save()

        return redirect("add_cachier")

    else:
        # Existing salon flow
        if "existing_salon" in request.session.keys():
            manager = CustomUser.objects.filter(
                groups__name='salon manager',
                user_salon=request.session.get('sub_salon')
            ).first()

            branch_id = request.session.get('sub_branch')

            if manager:
                if branch_id not in manager.branch_ids:
                    manager.branch_ids.append(branch_id)
                    manager.save()
            else:
                return render(request, 'subscriptions/add/manager.html', {'subscription_progress_step': 4})

            return redirect("add_cachier")

        return render(request, 'subscriptions/add/manager.html', {'subscription_progress_step': 4})


#
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def add_cachier(request):
    if request.method == 'POST':
        response = validate_sub_users(request)
        if not response['flag']:
            messages.error(request, response['msg'])
            return redirect('add_cachier')

        user = CustomUser()
        user.password = make_password(request.POST['password'].strip())
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        user.email = request.POST.get('email')
        user.username = request.POST.get('phone')
        user.phone = request.POST.get('phone')
        user.user_salon_id = request.session.get('sub_salon')
        user.branch_ids = []  # initialize list
        user.save()

        # Assign cashier group
        with schema_context('public'):
            my_group = Group.objects.get(name='cashier')
            my_group.user_set.add(user)

        # Assign branch
        branch_id = request.session.get('sub_branch')
        # branch_id = request.session.get('sub_branch_slug')
        if branch_id:
            user.branch_ids.append(branch_id)
            user.save()

        return redirect("sub_dates")

    return render(request, 'subscriptions/add/cachier.html', {'subscription_progress_step': 5})

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def add_cashier_if_not_exist(request, pk):
    branch = Branch.objects.get(id=pk)

    if request.method == 'POST':
        response = validate_sub_users(request)
        if not response['flag']:
            messages.error(request, response['msg'])
            return redirect('add_cachier')

        user = CustomUser()
        user.password = make_password(request.POST['password'].strip())
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        user.email = request.POST.get('email')
        user.username = request.POST.get('phone')
        user.phone = request.POST.get('phone')
        user.user_salon = branch.salon
        user.branch_ids = []  # initialize list
        user.save()

        # Assign cashier group
        my_group = Group.objects.get(name='cashier')
        my_group.user_set.add(user)

        # Assign branch
        if branch.id not in user.branch_ids:
            user.branch_ids.append(branch.id)
            user.save()

        return redirect("support_dashboard")

    context = {'branch': branch, 'subscription_progress_step': 5}
    return render(request, 'subscriptions/add/cashier_new.html', context)

    
@allowed_users(allowed_roles=['support'])
def add_manager_if_not_exist(request, pk):
    branch = Branch.objects.get(id=pk)

    if request.method == 'POST':
        response = validate_sub_users(request)
        if not response['flag']:
            messages.error(request, response['msg'])
            return redirect("support_dashboard")

        user = CustomUser()
        user.password = make_password(request.POST['password'].strip())
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        user.email = request.POST.get('email')
        user.username = request.POST.get('phone')
        user.phone = request.POST.get('phone')
        user.user_salon = branch.salon
        user.branch_ids = []  # initialize list
        user.save()

        # Assign group
        my_group = Group.objects.get(name='salon manager')
        my_group.user_set.add(user)

        # Assign branch
        if branch.id not in user.branch_ids:
            user.branch_ids.append(branch.id)
            user.save()

        return redirect("support_dashboard")

    context = {'branch': branch, 'subscription_progress_step': 4}
    return render(request, 'subscriptions/add/manager_new.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def sub_dates(request):
    if request.method == 'POST':

        package = Package.objects.get(id=request.POST.get('plan'))
        date_from = request.POST.get('date_from')

        sd = datetime.datetime.strptime(date_from, "%Y-%m-%d").date()
        date_to = sd + datetime.timedelta(days=package.days)

        branch_slug = request.session.get('sub_branch_slug')

        TenantModel = get_tenant_model()
        tenant_schema = None

        # Find tenant schema by slug (globally unique)
        for tenant in TenantModel.objects.exclude(schema_name="public"):
            with schema_context(tenant.schema_name):
                if "main_branch" not in connection.introspection.table_names():
                    continue
                if Branch.objects.filter(slug=branch_slug).exists():
                    tenant_schema = tenant.schema_name
                    break

        if not tenant_schema:
            messages.error(request, _("Branch not found in any tenant."))
            return redirect("add_subscription")

        # Update branch inside correct tenant
        with schema_context(tenant_schema):
            tenant_branch = Branch.objects.get(slug=branch_slug)
            tenant_branch.date_from = sd
            tenant_branch.date_to = date_to
            tenant_branch.status = 1
            tenant_branch.save()

        # Create subscription + payment in public
        with schema_context("public"):
            subscription_id = create_subscription(request, package, date_to)
            create_payment(request, tenant_branch.id, subscription_id)
            subscription = Subscription.objects.get(id=subscription_id)
            try:
                log = create_new_subscription_notification_log(
                    salon=subscription.salon,
                    branch_id=tenant_branch.id,
                    branch_name=tenant_branch.name,
                    expiry_date=date_to,
                    subscription=subscription,
                    user=request.user,
                )
                if log:
                    enqueue_or_send_srb_whatsapp_log(log)
            except (KeyError, SRBWhatsAppError):
                pass

        removeSessions(request)
        messages.success(request, _("subscription created..!"))
        return redirect("add_subscription")




    return render(request, 'subscriptions/add/dates.html',{
        'plans': Package.objects.all(),
        'tax_percent': KSA_VAT,
        'subscription_progress_step': 6,
        'selected_package_id': request.session.get('selected_package_id'),
    })
# creating new salon for subscrition

def generate_slug_from_arabic(name):
    # Convert Arabic text to Latin phonetic
    latin_text = unidecode(name)
    # Slugify normally
    return slugify(latin_text)


def normalize_salon_otp_phone(phone):
    return re.sub(r"\D", "", phone or "")


def build_salon_phone(country_code, phone):
    country_code = re.sub(r"\D", "", country_code or "966")
    phone = re.sub(r"\D", "", phone or "")
    if phone.startswith("00"):
        phone = phone[2:]
    if phone.startswith(country_code):
        return phone
    return f"{country_code}{phone.lstrip('0')}"


def valid_salon_phone(country_code, phone):
    country_code = re.sub(r"\D", "", country_code or "966")
    phone = re.sub(r"\D", "", phone or "")
    full_phone = build_salon_phone(country_code, phone)
    if country_code == "966":
        local_phone = phone
        if local_phone.startswith("00"):
            local_phone = local_phone[2:]
        if local_phone.startswith(country_code):
            local_phone = local_phone[len(country_code):]
        return (
            (
                local_phone.startswith("05")
                and len(local_phone) == 10
            )
            or (
                local_phone.startswith("5")
                and len(local_phone) == 9
            )
        ) and len(full_phone) <= 20
    return 6 <= len(phone) <= 14 and len(full_phone) <= 20


def salon_phone_otp_message(otp):
    return (
        f"رمز تأكيد رقم الجوال في SRB هو: {otp}\nهذا الرمز صالح لمدة 10 دقائق.\n"
        f"Your SRB phone verification code is: {otp}\nThis code expires in 10 minutes."
    )


def send_salon_phone_otp(phone, otp):
    to_phone = normalize_salon_otp_phone(phone)
    access_token = getattr(settings, "CARTAT_ACCESS_TOKEN", "")
    endpoint = getattr(settings, "CARTAT_TEXT_ENDPOINT", "https://api.cartat.net/message/text")

    if not access_token or not endpoint:
        raise ValueError(_("WhatsApp OTP settings are not configured."))

    response = requests.post(
        endpoint,
        json={"number": to_phone.lstrip("+"), "message": salon_phone_otp_message(otp)},
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
        timeout=20,
    )
    try:
        data = response.json()
    except ValueError:
        data = {}

    if response.status_code >= 400 or data.get("status") == "fail":
        raise ValueError(data.get("message") or response.text)

    return to_phone


def salon_phone_otp_state(request):
    state = request.session.get(SALON_PHONE_OTP_SESSION_KEY)
    if not state:
        return None

    expires_at = state.get("expires_at")
    if not expires_at or timezone.now().timestamp() > expires_at:
        request.session.pop(SALON_PHONE_OTP_SESSION_KEY, None)
        request.session.modified = True
        return None

    return state


def salon_phone_is_verified(request, phone):
    state = salon_phone_otp_state(request)
    phone = normalize_salon_otp_phone(phone)
    return bool(
        state
        and state.get("verified")
        and state.get("phone") == phone
    )


def send_new_salon_phone_otp_response(request):
    country_code = request.POST.get("phone_country_code") or "966"
    local_phone = request.POST.get("phone") or ""
    phone = build_salon_phone(country_code, local_phone)
    if not valid_salon_phone(country_code, local_phone):
        return JsonResponse({"ok": False, "message": _("check the phone number format..!")}, status=400)
    if Salon.objects.filter(phone=phone).exists():
        return JsonResponse({"ok": False, "message": _("phone is already existing")}, status=400)

    otp = f"{random.randint(0, 999999):06d}"
    request.session[SALON_PHONE_OTP_SESSION_KEY] = {
        "phone": phone,
        "otp_hash": make_password(otp),
        "attempts": 0,
        "verified": False,
        "expires_at": timezone.now().timestamp() + SALON_PHONE_OTP_TTL_SECONDS,
    }
    request.session.modified = True

    response = {"ok": True, "message": _("OTP sent successfully.")}
    try:
        send_salon_phone_otp(phone, otp)
    except Exception as exc:
        if getattr(settings, "IS_PRODUCTION", True):
            request.session.pop(SALON_PHONE_OTP_SESSION_KEY, None)
            request.session.modified = True
            return JsonResponse({"ok": False, "message": _("Could not send OTP. Please try again later.")}, status=500)
        response["message"] = _("WhatsApp is not configured locally. Use the test OTP shown.")
        response["debug_otp"] = otp

    return JsonResponse(response)


def verify_new_salon_phone_otp_response(request):
    phone = build_salon_phone(request.POST.get("phone_country_code") or "966", request.POST.get("phone") or "")
    otp = re.sub(r"\D", "", request.POST.get("otp") or "")
    state = salon_phone_otp_state(request)

    if not state or state.get("phone") != phone:
        return JsonResponse({"ok": False, "message": _("OTP expired. Please request a new code.")}, status=400)

    state["attempts"] = state.get("attempts", 0) + 1
    if state["attempts"] > SALON_PHONE_OTP_MAX_ATTEMPTS:
        request.session.pop(SALON_PHONE_OTP_SESSION_KEY, None)
        request.session.modified = True
        return JsonResponse({"ok": False, "message": _("Too many invalid attempts. Please request a new code.")}, status=400)

    if not check_password(otp, state.get("otp_hash")):
        request.session[SALON_PHONE_OTP_SESSION_KEY] = state
        request.session.modified = True
        return JsonResponse({"ok": False, "message": _("Invalid OTP.")}, status=400)

    state["verified"] = True
    request.session[SALON_PHONE_OTP_SESSION_KEY] = state
    request.session.modified = True
    return JsonResponse({"ok": True, "message": _("Phone number verified successfully.")})


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
@require_POST
def send_new_salon_phone_otp(request):
    return send_new_salon_phone_otp_response(request)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
@require_POST
def verify_new_salon_phone_otp(request):
    return verify_new_salon_phone_otp_response(request)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def new_salon(request):
    if request.method == 'POST':
        full_phone = build_salon_phone(request.POST.get('phone_country_code'), request.POST.get('phone'))
        response = validate_salon(request)
        if not response['flag']:
            messages.error(request, response['msg'])
            return redirect('add_subscription')
        if not salon_phone_is_verified(request, full_phone):
            messages.error(request, _("Please verify the phone number before continuing."))
            return redirect('add_subscription')
        if request.POST.get('tax_registered') == "yes" and not request.POST.get('tax_number'):
            messages.error(request, _("Please enter the tax number."))
            return redirect('add_subscription')

        subscription_plan = request.POST.get('subscription_plan') or Salon.PLAN_BASIC
        subscription_type = request.POST.get('subscription_type') or Salon.SUBSCRIPTION_MONTHLY
        package_id = request.POST.get('package_id') or request.session.get('selected_package_id')
        selected_package = Package.objects.filter(id=package_id).first() if str(package_id or "").isdigit() else None
        if selected_package:
            subscription_plan = selected_package.access_level
        if subscription_plan not in {Salon.PLAN_BASIC, Salon.PLAN_PREMIUM}:
            subscription_plan = Salon.PLAN_BASIC
        if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
            subscription_type = Salon.SUBSCRIPTION_MONTHLY

        with transaction.atomic():

            salon = Salon()
            salon.name = request.POST.get('name')
            salon.tax_status = request.POST.get('tax_registered') == "yes"
            salon.demo = True
            salon.tax_number = request.POST.get('tax_number') if salon.tax_status else ""
            salon.phone = full_phone
            salon.subscription_plan = subscription_plan
            salon.subscription_type = subscription_type
            salon.trial_days = 7
            salon.crm_enabled = subscription_plan == Salon.PLAN_PREMIUM
            salon.booking_enabled = subscription_plan == Salon.PLAN_PREMIUM

            # Save logo
            if request.FILES.get('logo'):
                filename = save_uploaded_media_file(request.FILES['logo'], 'logos')
                salon.logo = 'logos/' + filename

            # STEP 1 — TEMP SAVE to get ID
            salon.schema_name = "temp_schema"
            salon.save()

            # STEP 2 — Create VALID schema name
            schema = f"salon{salon.id}"

            salon.schema_name = schema
            salon.save()   # <-- THIS creates the tenant schema

            # Domain
            base_domain = getattr(settings, "BASE_DOMAIN", "localhost")
            domain_name = f"salon{salon.id}.{base_domain}"

            Domain.objects.create(
                domain=domain_name,
                tenant=salon,
                is_primary=True
            )
            seed_service_images_for_tenant(salon.schema_name)

        request.session['sub_salon'] = salon.id
        request.session['subscription_plan'] = salon.subscription_plan
        request.session['subscription_type'] = salon.subscription_type
        if selected_package:
            request.session['selected_package_id'] = selected_package.id
        return redirect("subscription_branch")



# creating new branch for subscrition
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def branch(request):
    salon_id = request.session.get('sub_salon')
    if not salon_id:
        return redirect('add_subscription')

    salon = Salon.objects.get(id=salon_id)

    if request.method == 'POST':
        subscription_plan = request.session.get('subscription_plan')
        subscription_type = request.session.get('subscription_type')
        if subscription_plan in {Salon.PLAN_BASIC, Salon.PLAN_PREMIUM}:
            salon.subscription_plan = subscription_plan
            salon.subscription_type = (
                subscription_type
                if subscription_type in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}
                else Salon.SUBSCRIPTION_MONTHLY
            )
            salon.trial_days = 7
            salon.crm_enabled = subscription_plan == Salon.PLAN_PREMIUM
            salon.booking_enabled = subscription_plan == Salon.PLAN_PREMIUM
            salon.save(update_fields=[
                'subscription_plan',
                'subscription_type',
                'trial_days',
                'crm_enabled',
                'booking_enabled',
            ])

        with schema_context(salon.schema_name):
            branch = Branch()
            branch.name = request.POST.get('name')
            branch.salon = salon
            branch.location = request.POST.get('location')
            branch.booking_status = bool(salon.has_booking_access and request.POST.get('booking_enabled'))
            branch.description = request.POST.get('description')
            branch.gender_type = request.POST.get('gender')
            branch.lat = request.POST.get('latitude')
            branch.longt = request.POST.get('longitude')
            branch.date_from = datetime.date.today()
            branch.date_to = branch.date_from + datetime.timedelta(days=salon.trial_days or 7)

            # -------------------------------
            # SCHEMA‑PREFIXED, DASH‑SAFE SLUG
            # -------------------------------
            raw_slug = request.POST.get('slug') or ""
            schema = salon.schema_name.lower()
            full_slug = f"{schema}-{raw_slug}".lower()
            branch.slug = full_slug
            # -------------------------------

            if request.FILES.get('banner'):
                file = save_uploaded_media_file(request.FILES['banner'], 'banners')
                branch.banner = 'banners/' + file

            branch.save()

            request.session['sub_branch'] = branch.id
            request.session['sub_branch_slug'] = branch.slug

        return redirect("add_manager")

    return render(
        request,
        'subscriptions/add/branch.html',
        {
            'map_key': settings.GOOGLE_MAP_KEY,
            'salon': salon,
            'subscription_plan': salon.subscription_plan,
            'subscription_progress_step': 3,
        }
    )

    
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def subscription_view(request, slug):
    TenantModel = get_tenant_model()

    branch = None
    tenant_schema = None

    # 1. Find which tenant contains this branch
    for tenant in TenantModel.objects.exclude(schema_name="public"):
        with schema_context(tenant.schema_name):
            if "main_branch" not in connection.introspection.table_names():
                continue
            b = Branch.objects.filter(slug=slug).first()
            if b:
                branch = b
                tenant_schema = tenant.schema_name
                break

    if not branch:
        messages.error(request, "Branch not found in any tenant.")
        return redirect("support_dashboard")

    # 2. Load tenant-specific data
    with schema_context(tenant_schema):

        manager = CustomUser.objects.filter(
            user_salon=branch.salon,          # ensure same tenant
            branch_ids__contains=branch.id,
            groups__name='salon manager'
        ).first()

        cashier = CustomUser.objects.filter(
            user_salon=branch.salon,          # ensure same tenant
            branch_ids__contains=branch.id,
            groups__name='cashier'
        ).first()

        flag = True
        if branch.date_to:
            flag = False if branch.date_to > datetime.date.today() else True

    # 3. Load subscriptions from PUBLIC schema
    with schema_context("public"):
        subs = list(
            Subscription.objects.select_related("salon", "support", "package")
            .filter(branch_id=branch.id, salon=branch.salon)
        )
        plans = list(
            Package.objects.filter(show_on_picker=True)
            .order_by("sort_order", "price", "name")
        )

    sub_total_due = sum(i.total for i in subs)
    sub_total_paid = sum(i.paid for i in subs)

    context = {
        'branch': branch,
        'flag': flag,
        'plans': plans,
        'tax_percent': KSA_VAT,
        'sub_total_due': sub_total_due,
        'sub_total_paid': sub_total_paid,
        'manager': manager,
        'cachier': cashier,
        'subscriptions': subs,
    }

    return render(request, 'subscriptions/view/subscription_view.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
@transaction.atomic
def renew_subscription(request):
    if request.method != 'POST':
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    TenantModel = get_tenant_model()

    branch_id = request.POST.get('branch_id')
    package_id = request.POST.get('plan')

    subscription_type = request.POST.get("subscription_type")
    if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
        messages.error(request, _("Please select a valid subscription type."))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    package = Package.objects.filter(id=package_id, show_on_picker=True).first()
    if not package:
        messages.error(request, _("Please select a valid package."))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    # 1. Find tenant schema
    tenant_schema = None
    tenant_branch = None

    for tenant in TenantModel.objects.exclude(schema_name="public"):
        with schema_context(tenant.schema_name):
            if "main_branch" not in connection.introspection.table_names():
                continue
            b = Branch.objects.filter(id=branch_id).first()
            if b:
                tenant_schema = tenant.schema_name
                tenant_branch = b
                break

    if not tenant_branch:
        messages.error(request, _("Branch not found in any tenant."))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    # 2. Validate payment
    try:
        paid_amount = Decimal(request.POST.get('paid') or 0)
    except (TypeError, ValueError, ArithmeticError):
        messages.error(request, _("Please enter valid payment amounts."))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    selected_price = package_price_for_subscription_type(package, subscription_type)
    tax_amount = (
        selected_price * Decimal(str(KSA_VAT)) / Decimal("100")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = selected_price + tax_amount

    if paid_amount < 0:
        messages.error(request, _("Payment amounts cannot be negative."))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    if paid_amount > total:
        messages.error(request, _("paying amount is greater than the total amount"))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    # 3. Compute date_to inside tenant schema
    with schema_context(tenant_schema):
        date_to = get_plan_date_until(request, package, tenant_branch)

        # Update tenant branch date_to inside tenant schema
        tenant_branch.date_to = date_to
        tenant_branch.save()

    # 4. NOW renew subscription in PUBLIC schema
    with schema_context("public"):
        # renew_subscriber(request, tenant_branch, package, date_to)
        renew_subscriber(
            request,
            branch_id=tenant_branch.id,
            salon_id=tenant_branch.salon_id,
            package=package,
            date_to=date_to,
            selected_price=selected_price,
            tax_amount=tax_amount,
            branch_name=tenant_branch.name,
        )

    messages.success(request, _("subscription created..!"))
    return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))



# subscription packages        
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def subscription_packages(request):
    if request.method == 'POST':
        form = PackageForm(request.POST)
        if form.is_valid():
            form.save()
        messages.success(request, _("successfull..!"))
        return redirect("subscription_packages")        
    else:
        context = {
            'package_form':PackageForm(),
            'packages':Package.objects.all(),
            'save':True
        }
    return render(request, 'subscriptions/packages/index.html',context) 

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def packages_edit(request,id):
    if request.method == 'POST':
        package = Package.objects.get(id=id)
        form = PackageForm(request.POST, instance=package)
        if form.is_valid():
            form.save()
        messages.success(request, _("successfull..!"))
        return redirect("subscription_packages") 

    package = Package.objects.get(id=id)
    form = PackageForm(instance=package)
    context = {
            'package_form':form,
            'packages':Package.objects.all(),
            'package_id':id,
            'save':False
        }
    return render(request, 'subscriptions/packages/index.html',context) 

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def packages_delete(request,id):
    package = Package.objects.get(id=id)
    package.delete()
    messages.success(request, _("successfull..!"))
    return redirect("subscription_packages")


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
@require_POST
def delete_salon(request, id):
    if not getattr(settings, "ALLOW_DESTRUCTIVE_SALON_DELETE", False):
        messages.error(request, _("Salon deletion is disabled by server policy."))
        return redirect("support_dashboard")

    try:
        salon = Salon.objects.get(id=id)
    except Salon.DoesNotExist:
        messages.error(request, _("Salon not found."))
        return redirect("support_dashboard")

    if salon.schema_name == "public":
        messages.error(request, _("The public schema cannot be deleted."))
        return redirect("support_dashboard")

    try:
        salon.delete(force_drop=True)
        messages.success(request, _("Salon deleted successfully."))
    except Exception as exc:
        messages.error(request, _("Could not delete salon: %(error)s") % {"error": exc})

    return redirect("support_dashboard")

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def subscription_payment(request):
    if request.method == 'POST':

        total = Decimal(request.POST.get('total', 0))
        paid = Decimal(request.POST.get('paid', 0))
        sub_id = request.POST.get('subscription_id')
        branch_id = request.POST.get('reck_branch_id')

        # Step 1: get tenant schema from PUBLIC branch table
        public_branch = Branch.objects.get(id=branch_id)
        tenant_schema = public_branch.salon.schema_name

        if paid > total:
            messages.error(request, _('paying amount is greater than the total amount'))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

        # Subscriptions and payments live in the public schema.
        with schema_context("public"):
            create_payment(request, branch_id, sub_id)
            Subscription.objects.filter(id=sub_id).update(paid=F('paid') + paid)

        messages.success(request, _('successful..!'))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))


@xframe_options_exempt
def subscription_invoice(request,id):
    with schema_context("public"):
        subscription = Subscription.objects.select_related("salon", "support", "package").get(id=id)
    fatoora_obj = Fatoora(
        seller_name=_('srb'),
        tax_number='301242369100003', # or "1234567891"
        invoice_date=subscription.created_at.strftime("%Y-%m-%d %H:%M"),
        total_amount=subscription.total, # or 100.0, 100.00, "100.0", "100.00"
        tax_amount=subscription.tax, # or 15.0, 15.00, "15.0", "15.00"
    )
    base_tlv = fatoora_obj.base64  
    contest = {
        'subscription':subscription,
        'go_back':request.META.get('HTTP_REFERER', '/'),
        'base_tlv':base_tlv,
    }
    return render(request, 'subscriptions/view/invoice.html',contest) 

def update_branch(request, slug):
    TenantModel = get_tenant_model()

    branch = None
    tenant_schema = None

    # 1. Find which tenant contains this branch
    for tenant in TenantModel.objects.exclude(schema_name="public"):
        with schema_context(tenant.schema_name):
            if "main_branch" not in connection.introspection.table_names():
                continue
            b = Branch.objects.filter(slug=slug).first()
            if b:
                branch = b
                tenant_schema = tenant.schema_name
                break

    if not branch:
        messages.error(request, "Branch not found in any tenant.")
        return redirect("support_dashboard")

    # 2. Now operate inside the correct tenant schema
    with schema_context(tenant_schema):

        if request.method == 'POST':
            update_branch_data(request, branch)
            messages.success(request, _('successfull..!'))
            return redirect("support_dashboard")

        # GET request → show form
        return render(
            request,
            'subscriptions/update/branch.html',
            {
                'branch': branch,
                'map_key': settings.GOOGLE_MAP_KEY
            }
        )


# method to update salon
def support_update_salon(request, id):
    try:
        salon = Salon.objects.get(id=id)
    except Salon.DoesNotExist:
        salon = None

    if not salon:
        messages.error(request, "Salon not found.")
        return redirect("support_dashboard")

    if request.method == 'POST':
        response = validate_salon(request, salon)
        if not response['flag']:
            messages.error(request, response['msg'])
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

        salon.name = request.POST.get('name')
        salon.tax_status = 1 if request.POST.get('tax_status') else 0
        salon.demo = 1 if request.POST.get('demo') else 0
        salon.tax_number = request.POST.get('tax_number')
        salon.phone = request.POST.get('phone')

        if request.FILES.get('logo'):
            file = save_uploaded_media_file(request.FILES['logo'], 'logos')
            salon.logo = 'logos/' + file

        salon.save()
        messages.success(request, _('successfull..!'))
        return redirect("support_dashboard")

    return render(request, 'subscriptions/update/salon.html', {'salon': salon})


def enqueue_or_send_srb_whatsapp_log(log):
    if log.status == SRBWhatsAppNotificationLog.STATUS_SKIPPED:
        return

    if getattr(settings, "SRB_WHATSAPP_SEND_SYNC", True):
        try:
            send_srb_whatsapp_notification_task(log.id)
        except Exception:
            pass
        return

    try:
        redis_url = getattr(settings, "REDIS_URL", "redis://127.0.0.1:6379/0")
        queue = Queue(connection=Redis.from_url(redis_url))
        queue.enqueue(send_srb_whatsapp_notification_task, log.id)
    except Exception:
        try:
            send_srb_whatsapp_notification_task(log.id)
        except Exception:
            pass


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def srb_whatsapp_config(request):
    config = SRBWhatsAppConfig.objects.order_by("-updated_at").first()
    if config is None:
        config = SRBWhatsAppConfig()

    if request.method == "POST":
        form = SRBWhatsAppConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, _("SRB WhatsApp configuration saved."))
            return redirect("srb_whatsapp_config")
    else:
        form = SRBWhatsAppConfigForm(instance=config)

    return render(request, "subscriptions/srb_whatsapp/config.html", {"form": form})


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def srb_whatsapp_templates(request):
    templates = SRBWhatsAppTemplate.objects.order_by("notification_type", "name")
    return render(request, "subscriptions/srb_whatsapp/templates.html", {"templates": templates})


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def srb_whatsapp_template_form(request, pk=None):
    template = SRBWhatsAppTemplate.objects.filter(id=pk).first() if pk else None

    if request.method == "POST":
        form = SRBWhatsAppTemplateForm(request.POST, instance=template)
        if form.is_valid():
            form.save()
            messages.success(request, _("WhatsApp template saved."))
            return redirect("srb_whatsapp_templates")
    else:
        form = SRBWhatsAppTemplateForm(instance=template)

    return render(
        request,
        "subscriptions/srb_whatsapp/template_form.html",
        {
            "form": form,
            "template": template,
        },
    )


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def srb_whatsapp_send(request):
    config = get_srb_whatsapp_config()

    if request.method == "POST":
        form = SRBWhatsAppNotificationForm(request.POST)
        if form.is_valid():
            selected_salons = form.cleaned_data["salons"]
            salon_ids = list(selected_salons.values_list("id", flat=True))
            message_template = form.cleaned_data["message_body"]
            selected_template = form.cleaned_data.get("template")
            if selected_template and not message_template:
                message_template = selected_template.body

            try:
                with transaction.atomic():
                    logs = create_srb_notification_logs(
                        notification_type=form.cleaned_data["notification_type"],
                        message_template=message_template,
                        user=request.user,
                        days_before=form.cleaned_data.get("days_before") or 0,
                        salon_ids=salon_ids,
                    )
                    unexpected_ids = {log.salon_id for log in logs} - set(salon_ids)
                    if unexpected_ids:
                        raise SRBWhatsAppError(
                            "Safety check stopped sending because an unselected salon was included."
                        )
            except (KeyError, SRBWhatsAppError) as exc:
                messages.error(request, str(exc))
                return redirect("srb_whatsapp_send")

            for log in logs:
                enqueue_or_send_srb_whatsapp_log(log)

            if logs:
                request.session["srb_whatsapp_last_log_ids"] = [log.id for log in logs]
                messages.success(
                    request,
                    _("WhatsApp notifications were prepared for sending.") + f" ({len(logs)})",
                )
            else:
                request.session["srb_whatsapp_last_log_ids"] = []
                messages.info(request, _("No matching subscriptions found."))

            return HttpResponseRedirect(reverse("srb_whatsapp_logs") + "?recent=1")
    else:
        template = get_active_srb_template(SRBWhatsAppNotificationLog.TYPE_EXPIRED)
        initial = {}
        if template:
            initial = {
                "template": template.id,
                "notification_type": template.notification_type,
                "days_before": template.days_before,
                "message_body": template.body,
            }
        form = SRBWhatsAppNotificationForm(initial=initial)

    return render(
        request,
        "subscriptions/srb_whatsapp/send.html",
        {
            "form": form,
            "config": config,
            "saved_templates": SRBWhatsAppTemplate.objects.filter(is_active=True).order_by("notification_type", "name"),
        },
    )


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def srb_whatsapp_logs(request):
    show_recent = request.GET.get("recent") == "1"
    logs = SRBWhatsAppNotificationLog.objects.select_related("salon", "subscription", "created_by")
    if show_recent:
        recent_ids = request.session.get("srb_whatsapp_last_log_ids", [])
        logs = logs.filter(id__in=recent_ids)
    logs = logs.order_by("-created_at")[:200]
    return render(
        request,
        "subscriptions/srb_whatsapp/logs.html",
        {"logs": logs, "show_recent": show_recent},
    )


def update_user(request, pk):
    user = CustomUser.objects.get(id=pk)
    form = CreateUserForm(instance=user)
    if request.method == "POST":
        user = CustomUser.objects.get(id=pk)
        first_name = request.POST.get('first_name', None).strip()
        last_name = request.POST.get('last_name', None).strip()
        email = request.POST.get('email', None).strip()
        username = request.POST.get('username', None).strip()
        password1 = request.POST.get('password1', None).strip()
        password2 = request.POST.get('password2', None).strip()
        if not first_name or not last_name or not email or not username :
            messages.error(request,_('Please fill all the data'))
            return redirect('update_subscription_user',pk=pk)
        else:
            user_existing = CustomUser.objects.filter(Q(email=email) | Q(username=username) ).filter(~Q(id=pk)).count()
            if user_existing > 0:
                messages.error(request,_('either username or email is already existing'))
                return redirect('update_subscription_user',pk=pk)
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.username = username
            user.phone = username
        if (password1 and not password2) or (password2 and not password1) :
            messages.error(request,_('Please fill both passwords'))
            return redirect('update_subscription_user',pk=pk)
        if (password1 and password2) and (password1 != password2):
            messages.error(request,_('Both passwords should be same'))
            return redirect('update_subscription_user',pk=pk)
        if (password1 and password2) and (password1 == password2):
            if (len(password1) < 6) or  (len(password2) < 6):
                messages.error(request,_('password length be 6 or more than 6'))
                return redirect('update_subscription_user',pk=pk)
            user.set_password(password1)
            user.save()
            messages.error(request,_('success'))
            return redirect('support_dashboard')
        user.save()
        messages.error(request,_('success'))
        return redirect('support_dashboard')
    else:
        context = {
                'form':form
            }
        return render(request, 'users/update.html', context)
        
        
def login_as(request, pk):
    user = CustomUser.objects.get(id=pk)
    login(request, user)

    # Tenant (Salon) is stored on the user
    tenant = user.user_salon
    if not tenant:
        messages.error(request, _("No salon assigned to this account."))
        return redirect("login")

    if is_tunnel_request(request):
        ensure_local_tenant_domain(tenant, request.get_host().split(":")[0].lower())
        token = signing.dumps({"user_id": user.id}, salt="local-login-as")
        return redirect(
            tunnel_absolute_uri(request, f"/members/local-login-as/{token}/?next=/branches_list/")
        )

    if getattr(settings, "IS_PRODUCTION", True):
        domain = tenant.domains.filter(is_primary=True).first()
        if not domain:
            messages.error(request, _("Salon domain not configured."))
            return redirect("login")
        return redirect(f"http://{domain.domain}/branches_list/")

    suffix = getattr(settings, "LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
    host = request.get_host()
    port = host.rsplit(":", 1)[1] if ":" in host else ""
    port_part = f":{port}" if port else ""
    ensure_local_tenant_domain(tenant, f"{tenant.schema_name}.{suffix}")
    token = signing.dumps({"user_id": user.id}, salt="local-login-as")
    return redirect(
        f"http://{tenant.schema_name}.{suffix}{port_part}/members/local-login-as/{token}/?next=/branches_list/"
    )
