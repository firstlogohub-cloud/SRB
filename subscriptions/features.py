from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from tenants.models import Salon


FEATURE_ZATCA = "zatca"
FEATURE_SALES = "sales"
FEATURE_SERVICES_PRODUCTS = "services_products"
FEATURE_SALON_BRANCH_PROFILE = "salon_branch_profile"
FEATURE_CASHBOX = "cashbox"
FEATURE_DAILY_SHIFT = "daily_shift"
FEATURE_USERS_PERMISSIONS = "users_permissions"
FEATURE_BASIC_REPORTS = "basic_reports"
FEATURE_TAX_REPORTS = "tax_reports"
FEATURE_CUSTOMERS_BASIC = "customers_basic"

FEATURE_PURCHASES = "purchases"
FEATURE_SUPPLIERS = "suppliers"
FEATURE_PAYROLL = "payroll"
FEATURE_COMMISSIONS = "commissions"
FEATURE_DEDUCTIONS_ADVANCES = "deductions_advances"
FEATURE_PROFIT_LOSS = "profit_loss"
FEATURE_PURCHASE_REPORTS = "purchase_reports"
FEATURE_DETAILED_EMPLOYEE_REPORTS = "detailed_employee_reports"
FEATURE_BOOKINGS = "bookings"
FEATURE_CRM = "crm"
FEATURE_WHATSAPP = "whatsapp"
FEATURE_APPOINTMENT_REMINDERS = "appointment_reminders"
FEATURE_INVENTORY_TRACKING = "inventory_tracking"
FEATURE_INVENTORY_ALERTS = "inventory_alerts"
FEATURE_MULTI_BRANCH = "multi_branch"
FEATURE_AI = "ai"


BASIC_FEATURES = {
    FEATURE_ZATCA,
    FEATURE_SALES,
    FEATURE_SERVICES_PRODUCTS,
    FEATURE_SALON_BRANCH_PROFILE,
    FEATURE_CASHBOX,
    FEATURE_DAILY_SHIFT,
    FEATURE_USERS_PERMISSIONS,
    FEATURE_BASIC_REPORTS,
    FEATURE_TAX_REPORTS,
    FEATURE_CUSTOMERS_BASIC,
}

PROFESSIONAL_FEATURES = BASIC_FEATURES | {
    FEATURE_PURCHASES,
    FEATURE_SUPPLIERS,
    FEATURE_PAYROLL,
    FEATURE_COMMISSIONS,
    FEATURE_DEDUCTIONS_ADVANCES,
    FEATURE_PROFIT_LOSS,
    FEATURE_PURCHASE_REPORTS,
    FEATURE_DETAILED_EMPLOYEE_REPORTS,
    FEATURE_BOOKINGS,
    FEATURE_CRM,
    FEATURE_WHATSAPP,
    FEATURE_APPOINTMENT_REMINDERS,
    FEATURE_INVENTORY_TRACKING,
    FEATURE_INVENTORY_ALERTS,
    FEATURE_MULTI_BRANCH,
    FEATURE_AI,
}

FEATURE_LABELS = {
    FEATURE_ZATCA: _("Electronic invoice integration (ZATCA)"),
    FEATURE_SALES: _("Sales invoices"),
    FEATURE_SERVICES_PRODUCTS: _("Services, products, and prices"),
    FEATURE_SALON_BRANCH_PROFILE: _("Salon and branch profile"),
    FEATURE_CASHBOX: _("Cashbox and cashier"),
    FEATURE_DAILY_SHIFT: _("Open and close daily shift"),
    FEATURE_USERS_PERMISSIONS: _("Users and basic permissions"),
    FEATURE_BASIC_REPORTS: _("Financial and operational reports"),
    FEATURE_TAX_REPORTS: _("Tax report"),
    FEATURE_CUSTOMERS_BASIC: _("Basic customer management"),
    FEATURE_PURCHASES: _("Purchase invoices"),
    FEATURE_SUPPLIERS: _("Supplier management"),
    FEATURE_PAYROLL: _("Payroll"),
    FEATURE_COMMISSIONS: _("Commissions"),
    FEATURE_DEDUCTIONS_ADVANCES: _("Advances and deductions"),
    FEATURE_PROFIT_LOSS: _("Profit and loss report"),
    FEATURE_PURCHASE_REPORTS: _("Purchase reports"),
    FEATURE_DETAILED_EMPLOYEE_REPORTS: _("Detailed employee reports"),
    FEATURE_BOOKINGS: _("Bookings and appointment management"),
    FEATURE_CRM: _("Customer CRM and history"),
    FEATURE_WHATSAPP: _("WhatsApp customer communication"),
    FEATURE_APPOINTMENT_REMINDERS: _("Automatic appointment reminders"),
    FEATURE_INVENTORY_TRACKING: _("Inventory quantity tracking"),
    FEATURE_INVENTORY_ALERTS: _("Low stock alerts"),
    FEATURE_MULTI_BRANCH: _("Multiple branches"),
    FEATURE_AI: _("AI assistant"),
}


URL_FEATURE_MAP = {
    "providers": FEATURE_SUPPLIERS,
    "create_provider": FEATURE_SUPPLIERS,
    "update_provider": FEATURE_SUPPLIERS,
    "delete_provider": FEATURE_SUPPLIERS,
    "service_providers": FEATURE_SUPPLIERS,
    "create_service_provider": FEATURE_SUPPLIERS,
    "update_service_provider": FEATURE_SUPPLIERS,
    "delete_service_provider": FEATURE_SUPPLIERS,
    "purchases": FEATURE_PURCHASES,
    "create_purchase": FEATURE_PURCHASES,
    "get_purchase_invoice": FEATURE_PURCHASES,
    "delete_purchase": FEATURE_PURCHASES,
    "purchases_report": FEATURE_PURCHASE_REPORTS,
    "print_purchases_report": FEATURE_PURCHASE_REPORTS,
    "purchases_tax_report": FEATURE_PURCHASE_REPORTS,
    "incidental_purchases": FEATURE_PURCHASES,
    "create_incidental_purchase": FEATURE_PURCHASES,
    "get_incidental_purchase_invoice": FEATURE_PURCHASES,
    "delete_incidental_purchase": FEATURE_PURCHASES,
    "general_expenses_items": FEATURE_PURCHASES,
    "create_general_expenses_item": FEATURE_PURCHASES,
    "update_general_expenses_item": FEATURE_PURCHASES,
    "delete_general_expenses_item": FEATURE_PURCHASES,
    "taxable_general_expenses": FEATURE_PURCHASES,
    "create_taxable_general_expenses": FEATURE_PURCHASES,
    "delete_taxable_general_expenses": FEATURE_PURCHASES,
    "untaxable_general_expenses": FEATURE_PURCHASES,
    "create_untaxable_general_expenses": FEATURE_PURCHASES,
    "delete_untaxable_general_expenses": FEATURE_PURCHASES,
    "commissions": FEATURE_COMMISSIONS,
    "update_commission": FEATURE_COMMISSIONS,
    "get_day_commission_report": FEATURE_COMMISSIONS,
    "print_day_commission_report": FEATURE_COMMISSIONS,
    "total_commissions_report": FEATURE_COMMISSIONS,
    "commissions_reckoning_report": FEATURE_COMMISSIONS,
    "deductions": FEATURE_DEDUCTIONS_ADVANCES,
    "create_deduction": FEATURE_DEDUCTIONS_ADVANCES,
    "update_deduction": FEATURE_DEDUCTIONS_ADVANCES,
    "delete_deduction": FEATURE_DEDUCTIONS_ADVANCES,
    "print_deduction": FEATURE_DEDUCTIONS_ADVANCES,
    "advances": FEATURE_DEDUCTIONS_ADVANCES,
    "create_advance": FEATURE_DEDUCTIONS_ADVANCES,
    "update_advance": FEATURE_DEDUCTIONS_ADVANCES,
    "delete_advance": FEATURE_DEDUCTIONS_ADVANCES,
    "print_advance": FEATURE_DEDUCTIONS_ADVANCES,
    "advances_deductions_report": FEATURE_DEDUCTIONS_ADVANCES,
    "employee_credits": FEATURE_DEDUCTIONS_ADVANCES,
    "salary_reckoning": FEATURE_PAYROLL,
    "update_salary": FEATURE_PAYROLL,
    "salary_path_report": FEATURE_PAYROLL,
    "employees_reckonings_list": FEATURE_PAYROLL,
    "employee_reckoning": FEATURE_PAYROLL,
    "print_employee_reckoning": FEATURE_PAYROLL,
    "profit_loss": FEATURE_PROFIT_LOSS,
    "profit_loss_range": FEATURE_PROFIT_LOSS,
    "detailed_employee_report": FEATURE_DETAILED_EMPLOYEE_REPORTS,
}

NAMESPACE_FEATURE_MAP = {
    "whatsapp_app": FEATURE_WHATSAPP,
    "tenant_ai": FEATURE_AI,
}

BOOKING_URL_NAMES = {
    "booking_index",
    "booking_list",
    "admin_booking_slotes",
    "admin_block_slotes",
    "admin_unblock_slote",
    "admin_make_booking",
    "booking_shifts",
    "update_shift",
    "delete_booking",
    "clear_booking",
    "booking_settings",
    "booking_settings_profile",
}

CRM_URL_NAMES = {
    "customer_profile",
}


def normalize_plan(plan):
    if plan == Salon.PLAN_PREMIUM:
        return Salon.PLAN_PREMIUM
    return Salon.PLAN_BASIC


def salon_has_legacy_full_access(salon):
    return bool(salon and getattr(salon, "subscription_plan", None) is None)


def features_for_plan(plan):
    return PROFESSIONAL_FEATURES if normalize_plan(plan) == Salon.PLAN_PREMIUM else BASIC_FEATURES


def salon_features(salon):
    if not salon:
        return PROFESSIONAL_FEATURES
    if salon_has_legacy_full_access(salon):
        return PROFESSIONAL_FEATURES
    return features_for_plan(getattr(salon, "subscription_plan", None))


def salon_has_feature(salon, feature):
    return feature in salon_features(salon)


def current_salon(request):
    salon = getattr(request, "tenant", None)
    if isinstance(salon, Salon):
        return salon

    user = getattr(request, "user", None)
    if user and getattr(user, "is_authenticated", False):
        user_salon = getattr(user, "user_salon", None)
        if user_salon:
            return user_salon

    salon_id = request.session.get("salon")
    if salon_id:
        try:
            return Salon.objects.filter(id=salon_id).first()
        except Exception:
            return None
    return None


def feature_for_resolver_match(resolver_match):
    if not resolver_match:
        return None
    namespace = getattr(resolver_match, "namespace", "")
    if namespace in NAMESPACE_FEATURE_MAP:
        return NAMESPACE_FEATURE_MAP[namespace]

    url_name = getattr(resolver_match, "url_name", "")
    if url_name in BOOKING_URL_NAMES:
        return FEATURE_BOOKINGS
    if url_name in CRM_URL_NAMES:
        return FEATURE_CRM
    return URL_FEATURE_MAP.get(url_name)


def plan_feature_context(salon):
    features = salon_features(salon)
    is_legacy = salon_has_legacy_full_access(salon)
    plan_name = _("Legacy Full Access")
    if not is_legacy:
        plan_name = _("Professional") if normalize_plan(getattr(salon, "subscription_plan", None)) == Salon.PLAN_PREMIUM else _("Basic Operations")
    return {
        "plan_features": {feature: feature in features for feature in PROFESSIONAL_FEATURES},
        "plan_feature_labels": FEATURE_LABELS,
        "plan_name": plan_name,
        "plan_is_legacy": is_legacy,
    }


def feature_locked_redirect_url():
    try:
        return reverse("index")
    except Exception:
        return "/"
