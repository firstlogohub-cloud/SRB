from datetime import date, timedelta

from django.db.models import Count, Max, Q, Sum
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from bookings.models import Bookings
from main.models import Customer, Order
from subscriptions.models import Notification
from subscriptions.notification_service import create_notification


INACTIVE_CUSTOMERS_FILTER = "inactive_30"
ACTIVE_CUSTOMERS_FILTER = "active_30"
VIP_CUSTOMERS_FILTER = "vip"
HIGH_SPENDERS_FILTER = "high_spenders"
FOLLOW_UP_FILTER = "follow_up"
ALL_CUSTOMERS_FILTER = "all"
HIGH_SPENDER_THRESHOLD = 2500
CRM_CUSTOMER_FILTERS = {
    ALL_CUSTOMERS_FILTER,
    INACTIVE_CUSTOMERS_FILTER,
    ACTIVE_CUSTOMERS_FILTER,
    VIP_CUSTOMERS_FILTER,
    HIGH_SPENDERS_FILTER,
    FOLLOW_UP_FILTER,
}


CRM_FILTER_ORDER = [
    ALL_CUSTOMERS_FILTER,
    VIP_CUSTOMERS_FILTER,
    ACTIVE_CUSTOMERS_FILTER,
    INACTIVE_CUSTOMERS_FILTER,
    HIGH_SPENDERS_FILTER,
    FOLLOW_UP_FILTER,
]


CRM_FILTER_LABELS = {
    ALL_CUSTOMERS_FILTER: {
        "ar": "كل العملاء",
        "en": "All customers",
        "description_ar": "كل العملاء المسجلين في الفرع.",
        "description_en": "All customers in this branch.",
    },
    VIP_CUSTOMERS_FILTER: {
        "ar": "VIP",
        "en": "VIP",
        "description_ar": "العملاء المصنفون كعملاء مميزين.",
        "description_en": "Customers marked as VIP.",
    },
    ACTIVE_CUSTOMERS_FILTER: {
        "ar": "زار خلال 30 يوم",
        "en": "Visited in 30 days",
        "description_ar": "عملاء لديهم زيارة مكتملة خلال آخر 30 يوم.",
        "description_en": "Customers with a completed visit in the last 30 days.",
    },
    INACTIVE_CUSTOMERS_FILTER: {
        "ar": "لم يزر 30 يوم",
        "en": "Inactive 30 days",
        "description_ar": "عملاء لم يكملوا زيارة مدفوعة خلال آخر 30 يوم.",
        "description_en": "Customers without a completed paid visit in the last 30 days.",
    },
    HIGH_SPENDERS_FILTER: {
        "ar": "أعلى صرف",
        "en": "High spenders",
        "description_ar": "عملاء إجمالي صرفهم 2500 ريال أو أكثر.",
        "description_en": "Customers with total spend of 2500 SAR or more.",
    },
    FOLLOW_UP_FILTER: {
        "ar": "متابعة",
        "en": "Follow-up",
        "description_ar": "عملاء تم تحديدهم للمتابعة.",
        "description_en": "Customers marked for follow-up.",
    },
}


def customer_filter_map():
    return {
        "all": ALL_CUSTOMERS_FILTER,
        "vip": VIP_CUSTOMERS_FILTER,
        "active_30": ACTIVE_CUSTOMERS_FILTER,
        "inactive_30": INACTIVE_CUSTOMERS_FILTER,
        "high_spenders": HIGH_SPENDERS_FILTER,
        "follow_up": FOLLOW_UP_FILTER,
    }


def crm_filter_tabs(counts=None):
    counts = counts or {}
    tabs = []
    for key in CRM_FILTER_ORDER:
        labels = CRM_FILTER_LABELS[key]
        tabs.append({
            "key": key,
            "label_ar": labels["ar"],
            "label_en": labels["en"],
            "description_ar": labels["description_ar"],
            "description_en": labels["description_en"],
            "count": counts.get(key, 0),
        })
    return tabs


def crm_cutoff_date(days=30):
    return date.today() - timedelta(days=days)


def customers_with_visit_stats(branch_id):
    return (
        Customer.objects.filter(branch=branch_id)
        .annotate(
            last_completed_visit=Max(
                "order__date_created",
                filter=Q(order__branch_id=branch_id) & ~Q(order__status="deleted"),
            ),
            completed_visits=Count(
                "order",
                filter=Q(order__branch_id=branch_id) & ~Q(order__status="deleted"),
                distinct=True,
            ),
            total_spend=Sum(
                "order__total",
                filter=Q(order__branch_id=branch_id) & ~Q(order__status="deleted"),
            ),
        )
        .order_by("name", "phone")
        .distinct()
    )


def apply_customer_filter(queryset, customer_filter, days=30):
    cutoff = crm_cutoff_date(days)
    if customer_filter == INACTIVE_CUSTOMERS_FILTER:
        return queryset.filter(
            Q(last_completed_visit__lt=cutoff) | Q(last_completed_visit__isnull=True)
        )
    if customer_filter == ACTIVE_CUSTOMERS_FILTER:
        return queryset.filter(last_completed_visit__gte=cutoff)
    if customer_filter == VIP_CUSTOMERS_FILTER:
        return queryset.filter(customer_level=Customer.VIP)
    if customer_filter == HIGH_SPENDERS_FILTER:
        return queryset.filter(total_spend__gte=HIGH_SPENDER_THRESHOLD)
    if customer_filter == FOLLOW_UP_FILTER:
        return queryset.filter(customer_level=Customer.FOLLOW_UP)
    return queryset


def get_crm_customers(branch_id, customer_filter=ALL_CUSTOMERS_FILTER, days=30):
    queryset = customers_with_visit_stats(branch_id)
    return apply_customer_filter(queryset, customer_filter, days)


def marketing_allowed_customers(queryset):
    return queryset.filter(whatsapp_opt_out=False)


def build_customer_meta(customers, days=30):
    cutoff = crm_cutoff_date(days)
    meta = {}
    for customer in customers:
        last_visit = getattr(customer, "last_completed_visit", None)
        total_spend = getattr(customer, "total_spend", 0) or 0
        customer_level = getattr(customer, "customer_level", Customer.REGULAR)
        is_inactive = last_visit is None or last_visit < cutoff
        is_active = last_visit is not None and last_visit >= cutoff
        is_vip = customer_level == Customer.VIP
        needs_follow_up = customer_level == Customer.FOLLOW_UP
        is_high_spender = total_spend >= HIGH_SPENDER_THRESHOLD
        tags = [
            tag.strip()
            for tag in (getattr(customer, "tags", "") or "").split(",")
            if tag.strip()
        ]
        segment_labels_ar = []
        segment_labels_en = []
        if is_vip:
            segment_labels_ar.append("VIP")
            segment_labels_en.append("VIP")
        if is_high_spender:
            segment_labels_ar.append("أعلى صرف")
            segment_labels_en.append("High spender")
        if needs_follow_up:
            segment_labels_ar.append("متابعة")
            segment_labels_en.append("Follow-up")
        if is_active:
            segment_labels_ar.append("زار خلال 30 يوم")
            segment_labels_en.append("Visited in 30 days")
        if is_inactive:
            segment_labels_ar.append("لم يزر 30 يوم")
            segment_labels_en.append("Inactive 30 days")
        meta[str(customer.id)] = {
            "last_visit": last_visit.isoformat() if last_visit else "",
            "visits": getattr(customer, "completed_visits", 0) or 0,
            "total_spend": float(total_spend),
            "customer_level": customer_level,
            "tags": tags,
            "active_30": is_active,
            "inactive_30": is_inactive,
            "vip": is_vip,
            "high_spender": is_high_spender,
            "follow_up": needs_follow_up,
            "segment_labels_ar": segment_labels_ar,
            "segment_labels_en": segment_labels_en,
            "primary_label_ar": segment_labels_ar[0] if segment_labels_ar else "عميل",
            "primary_label_en": segment_labels_en[0] if segment_labels_en else "Customer",
        }
    return meta


def inactive_customers_count(branch_id, days=30):
    return get_crm_customers(branch_id, INACTIVE_CUSTOMERS_FILTER, days).count()


def crm_segment_counts(branch_id, days=30):
    base = customers_with_visit_stats(branch_id)
    return {
        ALL_CUSTOMERS_FILTER: base.count(),
        VIP_CUSTOMERS_FILTER: apply_customer_filter(base, VIP_CUSTOMERS_FILTER, days).count(),
        INACTIVE_CUSTOMERS_FILTER: apply_customer_filter(base, INACTIVE_CUSTOMERS_FILTER, days).count(),
        HIGH_SPENDERS_FILTER: apply_customer_filter(base, HIGH_SPENDERS_FILTER, days).count(),
        FOLLOW_UP_FILTER: apply_customer_filter(base, FOLLOW_UP_FILTER, days).count(),
        ACTIVE_CUSTOMERS_FILTER: apply_customer_filter(base, ACTIVE_CUSTOMERS_FILTER, days).count(),
    }


def crm_dashboard_stats(branch_id, days=30):
    counts = crm_segment_counts(branch_id, days)
    customers = customers_with_visit_stats(branch_id)
    top_customers = customers.order_by("-total_spend", "-completed_visits")[:5]
    recent_activity = (
        Order.objects.filter(branch_id=branch_id)
        .exclude(status="deleted")
        .select_related("customer")
        .order_by("-date_created")[:6]
    )
    return {
        "counts": counts,
        "top_customers": top_customers,
        "recent_activity": recent_activity,
    }


def create_inactive_customers_notification(branch, count, days=30, tenant=None, actor=None):
    if count < 1:
        return None, False

    tenant = tenant or getattr(branch, "salon", None)
    today = date.today().isoformat()
    action_url = "%s?customer_filter=%s" % (
        reverse("whatsapp_app:send_test"),
        INACTIVE_CUSTOMERS_FILTER,
    )
    title = _("Inactive customers need follow-up")
    body = _("%(count)s customers have not completed a paid visit in the last %(days)s days.") % {
        "count": count,
        "days": days,
    }
    return create_notification(
        title=title,
        body=body,
        scope=Notification.SCOPE_BRANCH,
        notification_type=Notification.TYPE_WHATSAPP,
        priority=Notification.PRIORITY_WARNING,
        salon=getattr(branch, "salon", tenant),
        branch_id=branch.id,
        actor=actor,
        action_url=action_url,
        unique_key="whatsapp_crm:inactive:%s:%s:%s" % (
            getattr(tenant, "schema_name", "tenant"),
            branch.id,
            today,
        ),
        metadata={
            "branch_id": branch.id,
            "inactive_customers_count": count,
            "days": days,
            "customer_filter": INACTIVE_CUSTOMERS_FILTER,
        },
    )


def notify_inactive_customers(request, branch, count, days=30):
    actor = None
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        actor = user
    return create_inactive_customers_notification(
        branch,
        count,
        days=days,
        tenant=getattr(request, "tenant", None),
        actor=actor,
    )
