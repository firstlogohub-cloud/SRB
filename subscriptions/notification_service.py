from datetime import date, timedelta

from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_tenants.utils import schema_context

from tenants.models import Salon
from subscriptions.models import Notification, NotificationRead, Subscription


def user_is_support(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    try:
        return user.groups.filter(name="support").exists()
    except Exception:
        return False


def current_salon_for_request(request):
    salon = getattr(request, "tenant", None)
    if salon and isinstance(salon, Salon):
        return salon

    user = getattr(request, "user", None)
    if user and getattr(user, "is_authenticated", False):
        salon = getattr(user, "user_salon", None)
        if salon:
            return salon

    salon_id = request.session.get("salon")
    if salon_id:
        try:
            return Salon.objects.filter(id=salon_id).first()
        except Exception:
            return None
    return None


def visible_notifications_queryset(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return Notification.objects.none()

    queryset = Notification.objects.filter(is_active=True)
    user_filter = Q(target_user=user) | Q(scope=Notification.SCOPE_USER, target_user=user)

    if user_is_support(user):
        return queryset.filter(Q(scope=Notification.SCOPE_SRB) | user_filter).distinct()

    salon = current_salon_for_request(request)
    branch_id = request.session.get("branch_id")
    branch_ids = getattr(user, "branch_ids", None) or []

    salon_filter = Q()
    if salon:
        salon_filter |= Q(scope=Notification.SCOPE_SALON, salon=salon)
        salon_filter |= Q(scope=Notification.SCOPE_BRANCH, salon=salon, branch_id__isnull=True)
        if branch_id:
            salon_filter |= Q(scope=Notification.SCOPE_BRANCH, salon=salon, branch_id=branch_id)
        if branch_ids:
            salon_filter |= Q(scope=Notification.SCOPE_BRANCH, salon=salon, branch_id__in=branch_ids)

    return queryset.filter(user_filter | salon_filter).distinct()


def unread_notifications_queryset(request):
    user = getattr(request, "user", None)
    queryset = visible_notifications_queryset(request)
    if not user or not user.is_authenticated:
        return queryset.none()
    return queryset.exclude(reads__user=user)


def notification_context(request, limit=6):
    try:
        with schema_context("public"):
            unread_count = unread_notifications_queryset(request).count()
            latest = list(
                visible_notifications_queryset(request)
                .select_related("salon")
                .prefetch_related("reads")[:limit]
            )
            return {
                "notifications_unread_count": unread_count,
                "notifications_latest": latest,
            }
    except DatabaseError:
        return {"notifications_unread_count": 0, "notifications_latest": []}
    except Exception:
        return {"notifications_unread_count": 0, "notifications_latest": []}


def create_notification(
    *,
    title,
    body="",
    scope=Notification.SCOPE_USER,
    notification_type=Notification.TYPE_SYSTEM,
    priority=Notification.PRIORITY_INFO,
    salon=None,
    branch_id=None,
    target_user=None,
    actor=None,
    action_url="",
    unique_key="",
    metadata=None,
):
    with schema_context("public"):
        if unique_key:
            existing = Notification.objects.filter(unique_key=unique_key).first()
            if existing:
                return existing, False

        notification = Notification.objects.create(
            title=title,
            body=body,
            scope=scope,
            notification_type=notification_type,
            priority=priority,
            salon=salon,
            branch_id=branch_id,
            target_user=target_user,
            actor=actor,
            action_url=action_url,
            unique_key=unique_key,
            metadata=metadata or {},
        )
        return notification, True


def mark_notifications_read(request, notification_ids=None):
    user = request.user
    with schema_context("public"):
        queryset = visible_notifications_queryset(request)
        if notification_ids is not None:
            queryset = queryset.filter(id__in=notification_ids)

        reads = [
            NotificationRead(notification=notification, user=user)
            for notification in queryset.exclude(reads__user=user)
        ]
        if reads:
            NotificationRead.objects.bulk_create(reads, ignore_conflicts=True)
        return len(reads)


def seed_subscription_notifications(days_before=7):
    with schema_context("public"):
        today = date.today()
        created = 0
        subscriptions = list(
            Subscription.objects.select_related("salon")
            .filter(salon__isnull=False, date_to__isnull=False)
            .filter(date_to__lte=today + timedelta(days=days_before))
            .order_by("-date_to")[:250]
        )

        for subscription in subscriptions:
            is_expired = subscription.date_to < today
            remaining_days = (subscription.date_to - today).days
            title = _("Subscription expired") if is_expired else _("Subscription expiring soon")
            body = (
                _("The subscription has expired.")
                if is_expired
                else _("The subscription expires in %(days)s days.") % {"days": remaining_days}
            )
            priority = Notification.PRIORITY_DANGER if is_expired else Notification.PRIORITY_WARNING
            unique_key = "subscription:%s:%s" % (
                "expired" if is_expired else "expiring",
                subscription.id,
            )
            action_url = "/subscriptions/support_dashboard"
            notification, was_created = create_notification(
                title=title,
                body="%s - %s" % (subscription.salon.name, body),
                scope=Notification.SCOPE_SRB,
                notification_type=Notification.TYPE_SUBSCRIPTION,
                priority=priority,
                salon=subscription.salon,
                branch_id=subscription.branch_id,
                action_url=action_url,
                unique_key=unique_key,
                metadata={"subscription_id": subscription.id, "date_to": str(subscription.date_to)},
            )
            created += 1 if was_created else 0
        return created


def notify_new_booking(booking, actor=None):
    branch = getattr(booking, "branch", None)
    salon = getattr(branch, "salon", None) if branch else None
    customer_name = getattr(getattr(booking, "customer", None), "name", "") or getattr(booking, "custom_name", "")
    title = _("New booking")
    body = _("%(customer)s booked an appointment on %(date)s.") % {
        "customer": customer_name or _("Customer"),
        "date": booking.appointment_date,
    }
    return create_notification(
        title=title,
        body=body,
        scope=Notification.SCOPE_BRANCH,
        notification_type=Notification.TYPE_BOOKING,
        priority=Notification.PRIORITY_INFO,
        salon=salon,
        branch_id=getattr(booking, "branch_id", None),
        actor=actor,
        action_url="/bookings/",
        unique_key="booking:new:%s" % booking.id,
        metadata={"booking_id": booking.id},
    )
