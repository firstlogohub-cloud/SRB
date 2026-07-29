from decimal import Decimal
import logging
import re
from pathlib import Path
from django.conf import settings
from django.db import connection
from django.utils.translation import ugettext as _
from main.models import Branch
from tenants.models import Salon
from members.models import CustomUser, Package
from subscriptions.models import Payments, Subscription
import datetime
from django.core.files.storage import FileSystemStorage
from django_tenants.utils import schema_context, get_tenant_model

SERVICE_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
logger = logging.getLogger(__name__)

def slugify(s):
    s = s.lower().strip()
    s = re.sub(r'[^\w\s-]', '', s)
    s = re.sub(r'[\s_-]+', '-', s)
    s = re.sub(r'^-+|-+$', '', s)
    return s

def _normalized_subscription_phone(country_code, phone):
    country_code = re.sub(r"\D", "", country_code or "966")
    phone = re.sub(r"\D", "", phone or "")
    if phone.startswith("00"):
        phone = phone[2:]
    if phone.startswith(country_code):
        return phone, phone[len(country_code):]
    return f"{country_code}{phone.lstrip('0')}", phone


def _valid_subscription_phone(country_code, phone):
    full_phone, local_phone = _normalized_subscription_phone(country_code, phone)
    if not local_phone or len(full_phone) > 20:
        return False
    if country_code == "966":
        return (
            (local_phone.startswith("05") and len(local_phone) == 10)
            or (local_phone.startswith("5") and len(local_phone) == 9)
        )
    return 6 <= len(local_phone) <= 14


def validate_salon(request,self=False):
    data_bag = dict()
    data_bag["flag"] = True
    data_bag["msg"] = ''
    phone = request.POST['phone'].strip()
    country_code = re.sub(r"\D", "", request.POST.get('phone_country_code', '966'))
    normalized_phone, local_phone = _normalized_subscription_phone(country_code, phone)
    if not _valid_subscription_phone(country_code, phone):
        data_bag["flag"] = False
        data_bag["msg"] = _('phone number is wrong')
    if self == False:
        user_existing = Salon.objects.filter(phone=normalized_phone).count()
    else:
        user_existing = Salon.objects.filter (phone=normalized_phone).exclude (phone=self.phone).count() # excluding the current user from queryset
    if user_existing > 0:
        data_bag["flag"] = False
        data_bag["msg"] = _('phone is already existing')
    return data_bag

def validate_sub_users(request):
    data_bag = dict()
    data_bag["flag"] = True
    data_bag["msg"] = ''
    if (request.POST['phone'].strip().isnumeric() == False) or (len(request.POST['phone'].strip()) < 10):
        data_bag["flag"] = False
        data_bag["msg"] = _('phone number is invalid')
    user_existing = CustomUser.objects.filter(phone=request.POST['phone']).count()
    if user_existing > 0:
        data_bag["flag"] = False
        data_bag["msg"] = _('phone is already existing')
    user_existing = CustomUser.objects.filter(email=request.POST['email']).count()
    if user_existing > 0:
        data_bag["flag"] = False
        data_bag["msg"] = _('email is already existing')
    user_existing = CustomUser.objects.filter(username=request.POST['phone']).count()
    if user_existing > 0:
        data_bag["flag"] = False
        data_bag["msg"] = _('username is already existing')
    if not request.POST['phone'].strip().startswith('05'):
        data_bag["flag"] = False
        data_bag["msg"] = _('check the phone number format..!')
    return data_bag

# delete sessions
def removeSessions(request):
    if "sub_salon" in request.session.keys():
      del request.session['sub_salon']
    if "sub_branch" in request.session.keys():
      del request.session['sub_branch']
    if "existing_salon" in request.session.keys():
      del request.session['existing_salon']
    if "subscription_plan" in request.session.keys():
      del request.session['subscription_plan']
    if "subscription_type" in request.session.keys():
      del request.session['subscription_type']
    if "selected_package_id" in request.session.keys():
      del request.session['selected_package_id']


def _normalize_media_path(path):
    return str(path or "").replace("\\", "/").lstrip("/")


def _service_image_paths_from_source_schema(source_schema):
    from main.models import Image

    if not source_schema:
        return []

    try:
        with schema_context(source_schema):
            paths = Image.objects.exclude(image="").order_by("id").values_list("image", flat=True)
            return [_normalize_media_path(path) for path in paths if path]
    except Exception:
        return []


def _service_image_paths_from_media_root():
    services_dir = Path(settings.MEDIA_ROOT) / "services"
    if not services_dir.exists():
        return []

    paths = []
    for file_path in sorted(services_dir.iterdir(), key=lambda item: item.name.lower()):
        if file_path.is_file() and file_path.suffix.lower() in SERVICE_IMAGE_EXTENSIONS:
            paths.append(f"services/{file_path.name}")
    return paths


def seed_service_images_for_tenant(target_schema, source_schema=None):
    from main.models import Image

    if not target_schema or target_schema == "public":
        return 0

    source_schema = source_schema or getattr(settings, "SERVICE_IMAGE_SOURCE_SCHEMA", "salon2")
    image_paths = _service_image_paths_from_source_schema(source_schema)
    if not image_paths:
        image_paths = _service_image_paths_from_media_root()

    unique_paths = []
    seen = set()
    for path in image_paths:
        normalized = _normalize_media_path(path)
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique_paths.append(normalized)

    if not unique_paths:
        return 0

    with schema_context(target_schema):
        if "main_image" not in connection.introspection.table_names():
            return 0

        existing_paths = {
            _normalize_media_path(path)
            for path in Image.objects.exclude(image="").values_list("image", flat=True)
        }
        images_to_create = [
            Image(image=path)
            for path in unique_paths
            if path not in existing_paths
        ]
        if not images_to_create:
            return 0

        Image.objects.bulk_create(images_to_create)
        return len(images_to_create)

def create_subscription(request,package,date_to):
    subscription = Subscription()
    subscription.date_from = request.POST.get('date_from', False)
    subscription.date_to = date_to
    subscription.branch_id = request.session.get('sub_branch')
    subscription.salon_id = request.session.get('sub_salon')
    subscription.price = package.price
    subscription.paid = request.POST.get('paid', False)
    subscription.tax = request.POST.get('tax_amount', False)
    subscription.total =(Decimal(package.price)+Decimal(subscription.tax))
    subscription.package =package
    if not request.user.is_anonymous:
        subscription.support_id = request.user.id
    subscription.save()
    try:
        from subscriptions.notification_service import create_notification
        from subscriptions.models import Notification

        salon = Salon.objects.filter(id=subscription.salon_id).first()
        create_notification(
            title=_("New subscription"),
            body=_("A new subscription has been created for %(salon)s.") % {"salon": salon.name if salon else ""},
            scope=Notification.SCOPE_SRB,
            notification_type=Notification.TYPE_SUBSCRIPTION,
            priority=Notification.PRIORITY_SUCCESS,
            salon=salon,
            branch_id=subscription.branch_id,
            actor=request.user if not request.user.is_anonymous else None,
            action_url="/subscriptions/support_dashboard",
            unique_key="subscription:new:%s" % subscription.id,
            metadata={"subscription_id": subscription.id},
        )
        create_notification(
            title=_("Subscription activated"),
            body=_("Your branch subscription has been activated."),
            scope=Notification.SCOPE_BRANCH,
            notification_type=Notification.TYPE_SUBSCRIPTION,
            priority=Notification.PRIORITY_SUCCESS,
            salon=salon,
            branch_id=subscription.branch_id,
            actor=request.user if not request.user.is_anonymous else None,
            action_url="/dashboard",
            unique_key="subscription:activated:%s" % subscription.id,
            metadata={"subscription_id": subscription.id},
        )
    except Exception:
        logger.exception(
            "Failed to create SRB WhatsApp renewal automation logs for salon %s",
            salon_id,
        )
    return subscription.id


def create_payment(request,branch_id,subscription_id):
    method = request.POST.get("payment_method") or Payments.METHOD_BANK_TRANSFER
    status = request.POST.get("payment_status")
    if status not in dict(Payments.STATUS_CHOICES):
        status = Payments.STATUS_PENDING_REVIEW if method == Payments.METHOD_BANK_TRANSFER else Payments.STATUS_PAID

    payment = Payments()
    payment.amount = request.POST.get('paid', False)
    payment.branch_id = branch_id
    payment.subscription_id = subscription_id
    payment.payment_method = method
    payment.status = status
    payment.reference = (request.POST.get("reference") or "").strip()
    payment.card_brand = (request.POST.get("card_brand") or "").strip()[:30]
    payment.card_last4 = (request.POST.get("card_last4") or "").strip()[-4:]
    if request.FILES.get("receipt_file"):
        payment.receipt_file = request.FILES["receipt_file"]
    payment.metadata = {
        "gateway_phone": (request.POST.get("gateway_phone") or "").strip(),
        "gateway_note": (request.POST.get("gateway_note") or "").strip(),
    }
    if not request.user.is_anonymous:
        payment.support_id = request.user.id
    payment.save()
    return payment


def apply_package_access_to_salon(salon, package, subscription_type=None):
    if not salon or not package:
        return

    access_level = getattr(package, "access_level", None)
    if access_level not in {Salon.PLAN_BASIC, Salon.PLAN_PREMIUM}:
        return

    if subscription_type not in {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}:
        subscription_type = salon.subscription_type or Salon.SUBSCRIPTION_MONTHLY

    salon.subscription_plan = access_level
    salon.subscription_type = subscription_type
    salon.crm_enabled = access_level == Salon.PLAN_PREMIUM
    salon.booking_enabled = access_level == Salon.PLAN_PREMIUM
    salon.save(update_fields=[
        "subscription_plan",
        "subscription_type",
        "crm_enabled",
        "booking_enabled",
    ])


def package_price_for_subscription_type(package, subscription_type):
    if subscription_type == Salon.SUBSCRIPTION_SECONDARY:
        return Decimal(package.secondary_display_price)
    return Decimal(package.price)


def package_days_for_subscription_type(package, subscription_type):
    if subscription_type == Salon.SUBSCRIPTION_SECONDARY:
        return 365
    return package.days


def renew_subscriber(
    request,
    branch_id,
    salon_id,
    package,
    date_to,
    selected_price=None,
    tax_amount=None,
    branch_name="",
):

    subscription = Subscription()

    # date_from logic
    if request.POST.get('date_from'):
        subscription.date_from = request.POST.get('date_from')
    else:
        subscription.date_from = date_to

    # Public schema Salon
    subscription.salon_id = salon_id

    # Branch ID (integer only)
    subscription.branch_id = branch_id

    # Subscription fields
    subscription.date_to = date_to
    subscription_type = request.POST.get("subscription_type")
    if selected_price is None:
        selected_price = package_price_for_subscription_type(package, subscription_type)
    if tax_amount is None:
        tax_amount = Decimal(request.POST.get('tax_amount') or 0)
    subscription.price = selected_price
    subscription.tax = tax_amount
    subscription.paid = request.POST.get('paid') or 0
    subscription.total = selected_price + tax_amount
    subscription.package = package

    if not request.user.is_anonymous:
        subscription.support_id = request.user.id

    subscription.save()

    apply_package_access_to_salon(
        Salon.objects.filter(id=salon_id).first(),
        package,
        request.POST.get("subscription_type"),
    )

    try:
        from subscriptions.models import SRBWhatsAppAutomation
        from subscriptions.srb_whatsapp_notification_service import (
            create_event_automation_logs,
        )
        from subscriptions.srb_whatsapp_queue import enqueue_notification_log

        salon = Salon.objects.filter(id=salon_id).first()
        event_logs = create_event_automation_logs(
            event=SRBWhatsAppAutomation.EVENT_RENEWED,
            salon=salon,
            branch_id=branch_id,
            branch_name=branch_name,
            expiry_date=date_to.date() if hasattr(date_to, "date") else date_to,
            subscription=subscription,
            user=request.user if not request.user.is_anonymous else None,
        )
        for event_log in event_logs:
            enqueue_notification_log(event_log)
    except Exception:
        pass

    # Payment in public schema
    with schema_context("public"):
        create_payment(request, branch_id, subscription.id)

    try:
        from subscriptions.notification_service import create_notification
        from subscriptions.models import Notification

        salon = Salon.objects.filter(id=salon_id).first()
        create_notification(
            title=_("Subscription renewed"),
            body=_("The subscription has been renewed until %(date)s.") % {"date": date_to},
            scope=Notification.SCOPE_SRB,
            notification_type=Notification.TYPE_SUBSCRIPTION,
            priority=Notification.PRIORITY_SUCCESS,
            salon=salon,
            branch_id=branch_id,
            actor=request.user if not request.user.is_anonymous else None,
            action_url="/subscriptions/support_dashboard",
            unique_key="subscription:renewed:srb:%s" % subscription.id,
            metadata={"subscription_id": subscription.id},
        )
        create_notification(
            title=_("Subscription renewed"),
            body=_("Your branch subscription has been renewed until %(date)s.") % {"date": date_to},
            scope=Notification.SCOPE_BRANCH,
            notification_type=Notification.TYPE_SUBSCRIPTION,
            priority=Notification.PRIORITY_SUCCESS,
            salon=salon,
            branch_id=branch_id,
            actor=request.user if not request.user.is_anonymous else None,
            action_url="/dashboard",
            unique_key="subscription:renewed:branch:%s" % subscription.id,
            metadata={"subscription_id": subscription.id},
        )
    except Exception:
        pass

    return subscription.id


def get_plan_date_until(request,package,branch):
    subscription_type = request.POST.get("subscription_type")
    subscription_days = package_days_for_subscription_type(package, subscription_type)
    if request.POST.get('date_from'):
        sd = datetime.datetime.strptime(request.POST.get('date_from'), "%Y-%m-%d")
        date_to = sd + datetime.timedelta(days=subscription_days)
    else:
        sd = datetime.datetime.strptime(str(branch.date_to), "%Y-%m-%d")
        date_to = sd + datetime.timedelta(days=subscription_days)
    return date_to

def update_branch_data(request,branch):
    branch.name = request.POST.get('name', False)
    branch.location = request.POST.get('location', False)
    if request.POST.get('booking_enabled'):
        branch.booking_status = 1
    else:
        branch.booking_status = 0
    branch.description = request.POST.get('description', False)
    branch.gender_type = request.POST.get('gender', False)
    branch.lat = request.POST.get('latitude', False)
    branch.longt = request.POST.get('longitude', False)

    raw_slug = request.POST.get('slug') or ""
    schema = connection.schema_name.lower()
    full_slug = f"{schema}-{raw_slug}".lower()
    branch.slug = full_slug

    # branch.slug = request.POST.get('slug', False)
    if request.POST.get('status'):
        branch.status = 1
    else:
        branch.status = 0
    if bool(request.FILES.get('banner', False)) == True:
        banner = request.FILES['banner']
        fss = FileSystemStorage(location='media/banners')
        file = fss.save(banner.name, banner)
        branch.banner = 'banners/'+file
