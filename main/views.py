from django.db.models.expressions import F, Value
from django.shortcuts import get_object_or_404, render, redirect
from django.db.models import Count, Case, When,FloatField,Sum,Q
from django.contrib.auth import authenticate, login, logout
from .models import *
from bookings.models import Bookings,EmployeeSchedules
from datetime import date
from members.models import CustomUser
from .forms import *
from datetime import datetime,timedelta
from django.contrib import messages
from django.utils.translation import ugettext as _
from django.utils import translation
from django.urls import resolve
import json
from django.db.models.functions import TruncMonth, datetime
from datetime import datetime
from decimal import Context, Decimal
from django.http import HttpResponse
from django.http import JsonResponse
from django.template.loader import get_template
from xhtml2pdf.config.httpconfig import httpConfig
from xhtml2pdf import pisa
from django.contrib.staticfiles import finders
from main.fatoora import Fatoora
from django.contrib.auth.forms import UserCreationForm
from .decorators import allowed_users
from django.contrib.auth.models import Group
import calendar
from django.db.models.functions import Coalesce
from django.views.decorators.cache import cache_control
from django.views.decorators.clickjacking import xframe_options_exempt
import csv
from django.core.exceptions import ObjectDoesNotExist
from .utils import get_current_month_days, get_hours_of_current_day, get_shift_hours, getLastSixMonths,get_six_months_sales,get_six_months_purchases,get_current_month_sales,get_current_month_purchases
from tenants.models import Salon
from django.contrib.auth.decorators import login_required
from django.db import connection, transaction
from django.db.models import Q
from bookings.models import BookingShifts
from global_permissions.models import GlobalPermission
from main.utils import check_branch_access
from django.core.paginator import Paginator
from django.conf import settings
from decimal import Decimal
import json
import hashlib
import base64
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F
from django.urls import resolve
from django.utils.dateparse import parse_datetime
from django.utils.timezone import make_aware
# from invoicing.services.invoices import create_and_report_invoice

from invoicing.models import ZatcaConfig, Invoice
from invoicing.services.invoice_helper import invoice_helper
from invoicing.services.einvoice_signer import einvoice_signer
from invoicing.services.api_helper import api_helper
from lxml import etree
import base64
import uuid
import json
from django.apps import apps
import os
from urllib.parse import urlencode

from django_tenants.utils import schema_context
from whatsapp_app.crm import (
    ACTIVE_CUSTOMERS_FILTER,
    ALL_CUSTOMERS_FILTER,
    CRM_CUSTOMER_FILTERS,
    FOLLOW_UP_FILTER,
    HIGH_SPENDERS_FILTER,
    INACTIVE_CUSTOMERS_FILTER,
    VIP_CUSTOMERS_FILTER,
    crm_segment_counts,
    get_crm_customers,
)


# the main website
def home(request):
    # redirecting users to login page
    return redirect("login")
    # if you want to redirect users to brnch list , uncomment the following codes
    # context = {
    #     'branches': Branch.objects.all()
    # }
    # return render(request, 'site/branches.html', context)

# Branch details
def branch_details(request,slug):
    branch = Branch.objects.get(slug=slug)
    context = {
        'branch':branch,
        'shifts':BookingShifts.objects.filter(branch_id=branch.id).all()
    }
    return render(request, 'site/branch_details.html', context)

def zero_if_none(value):
    return value if value is not None else 0

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager','cashier'])
def index(request):
    # Ensure branch is selected in session
    branch_id = request.session.get('branch_id')
    if not branch_id:
        # redirect to branch selection page inside tenant
        return redirect("login")

    # Resolve current url name
    current_url = resolve(request.path_info).url_name

    # Tenant models: Branch etc. run in tenant schema thanks to middleware
    try:
        user_branch = Branch.objects.get(id=branch_id)
    except Branch.DoesNotExist:
        # Branch no longer exists in this tenant; clear session and redirect
        request.session.pop('branch_id', None)
        return redirect("login")

    if user_branch.date_to and user_branch.date_to < date.today():
        language_code = getattr(request, "LANGUAGE_CODE", None) or translation.get_language() or "ar"
        support_whatsapp_number = getattr(settings, "SUPPORT_WHATSAPP_NUMBER", "966506639127")
        if getattr(settings, "IS_PRODUCTION", True):
            public_login_url = "https://app.srbapp.com/login_user/"
        else:
            public_base_url = getattr(settings, "FRONTEND_BASE_URL", "http://localhost:8000")
            public_login_url = f"{public_base_url.rstrip('/')}/login_user/"
        return render(
            request,
            "subscriptions/locked.html",
            {
                "branch": user_branch,
                "expired_until": user_branch.date_to,
                "payment_url": f"{reverse('subscription_payment')}?branch_id={user_branch.id}&lang={language_code}",
                "support_whatsapp_url": f"https://wa.me/{support_whatsapp_number}",
                "public_login_url": public_login_url,
            },
        )

    # Shift handling
    shift = Shift.objects.filter(branch=user_branch).last()
    now = datetime.now()

    if shift:
        shift_start = shift.start_at
        if shift.end_at is not None:
            shift_end = shift.end_at
            shift_status = False
        else:
            shift_end = now
            shift_status = True
    else:
        shift_start = now
        shift_end = now
        shift_status = False

    # Orders
    orders_qs = Order.objects.filter(branch=user_branch).exclude(status="deleted")
    total_orders = orders_qs.count()
    total_orders_last_shift = orders_qs.filter(date_created__range=(shift_start, shift_end)).count()

    total_sales = zero_if_none(orders_qs.aggregate(sum=Sum('total')).get('sum'))
    total_sales_this_month = zero_if_none(
        orders_qs.filter(date_created__month=now.month, date_created__year=now.year).aggregate(sum=Sum('total')).get('sum')
    )
    total_sales_today = zero_if_none(
        orders_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(sum=Sum('total')).get('sum')
    )

    total_credit_sales = zero_if_none(orders_qs.filter(payment_method='online').aggregate(sum=Sum('total')).get('sum'))
    total_credit_sales_this_month = zero_if_none(
        orders_qs.filter(date_created__month=now.month, date_created__year=now.year, payment_method='online').aggregate(sum=Sum('total')).get('sum')
    )
    total_credit_sales_today = zero_if_none(
        orders_qs.filter(date_created__range=(shift_start, shift_end), payment_method='online').aggregate(sum=Sum('total')).get('sum')
    )

    total_cash_sales = zero_if_none(orders_qs.filter(payment_method='cash').aggregate(sum=Sum('total')).get('sum'))
    total_cash_sales_this_month = zero_if_none(
        orders_qs.filter(date_created__month=now.month, date_created__year=now.year, payment_method='cash').aggregate(sum=Sum('total')).get('sum')
    )
    total_cash_sales_today = zero_if_none(
        orders_qs.filter(date_created__range=(shift_start, shift_end), payment_method='cash').aggregate(sum=Sum('total')).get('sum')
    )

    sales_invoices_count = orders_qs.count()
    sales_invoices_count_this_month = orders_qs.filter(date_created__month=now.month, date_created__year=now.year).count()
    sales_invoices_count_today = orders_qs.filter(date_created__range=(shift_start, shift_end)).count()

    total_sales_last_shift = zero_if_none(orders_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(sum=Sum('total')).get('sum'))
    total_cash_sales_last_shift = zero_if_none(orders_qs.filter(date_created__range=(shift_start, shift_end), payment_method="cash").aggregate(sum=Sum('total')).get('sum'))
    total_credit_sales_last_shift = zero_if_none(orders_qs.filter(date_created__range=(shift_start, shift_end), payment_method="online").aggregate(sum=Sum('total')).get('sum'))

    # Purchases
    purchases_qs = Purchase.objects.filter(branch=user_branch)
    total_purchases = zero_if_none(purchases_qs.aggregate(sum=Sum(F('total'))).get('sum'))
    total_purchases_this_month = zero_if_none(purchases_qs.filter(date_created__month=now.month, date_created__year=now.year).aggregate(sum=Sum(F('total'))).get('sum'))
    total_purchases_today = zero_if_none(purchases_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(sum=Sum(F('total'))).get('sum'))
    total_purchases_last_shift = zero_if_none(purchases_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(sum=Sum(F('total'))).get('sum'))

    # Incidental purchases
    incidental_qs = IncidentalPurchase.objects.filter(branch=user_branch)
    total_incidental_purchases = zero_if_none(incidental_qs.aggregate(sum=Sum(F('total'))).get('sum'))
    total_incidental_purchases_this_month = zero_if_none(incidental_qs.filter(date_created__month=now.month, date_created__year=now.year).aggregate(sum=Sum(F('total'))).get('sum'))
    total_incidental_purchases_today = zero_if_none(incidental_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(sum=Sum(F('total'))).get('sum'))
    total_incidental_purchases_last_shift = zero_if_none(incidental_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(total=Sum(F('total'))).get('total'))

    # General expenses
    general_qs = GeneralExpense.objects.filter(branch=user_branch)
    total_general_expenses = zero_if_none(general_qs.aggregate(sum=Sum(F('total'))).get('sum'))
    total_general_expenses_this_month = zero_if_none(general_qs.filter(date_created__month=now.month, date_created__year=now.year).aggregate(sum=Sum(F('total'))).get('sum'))
    total_general_expenses_today = zero_if_none(general_qs.filter(date_created__range=(shift_start, shift_end)).aggregate(sum=Sum(F('total'))).get('sum'))

    # Customers count (customer.branch is M2M)
    total_customers = Customer.objects.filter(branch=user_branch).count()

    # Charts helpers (your existing functions)
    last_six_months, months_names = getLastSixMonths(5)
    sales_chart = get_six_months_sales(request, last_six_months)
    purchases_chart = get_six_months_purchases(request, last_six_months)
    current_month_sales_chart = get_current_month_sales(request)
    current_month_purchases_chart = get_current_month_purchases(request)
    current_month_days = get_current_month_days(request)

    # Last shift bounds (safe)
    last_shift = Shift.objects.filter(branch=user_branch).last()
    if last_shift:
        last_start = last_shift.start_at
        last_end = last_shift.end_at if last_shift.end_at is not None else now
    else:
        last_start = now
        last_end = now

    # Cashiers: public users who have branch id in their branch_ids JSONField
    cashiers = CustomUser.objects.filter(branch_ids__contains=[user_branch.id]).filter(user_salon_id=request.session["salon"]).exclude(id=request.user.id)

    # Services top 4
    services = Service.objects.filter(branch=user_branch).annotate(
        total_sum=Sum(F('orderservice__sale_price') * F('orderservice__quantity'), output_field=models.FloatField())
    ).order_by('-total_sum')[:4]

    services_arr = []
    services_totals_arr = []
    for service in services:
        services_arr.append(service.name)
        services_totals_arr.append(Decimal(service.total_sum) if service.total_sum else Decimal(0))

    # JSON formatting — kept similar to original
    services_arr = json.dumps(services_arr).replace('&#x27;', '""').replace("]", '').replace("[", '')
    services_totals_arr = json.dumps(services_totals_arr, default=str).replace('&#x27;', '""').replace("]", '').replace("[", '')

    # Services this month
    services_this_months = Service.objects.filter(
        branch=user_branch,
        orderservice__order_id__date_created__month=now.month,
        orderservice__order_id__date_created__year=now.year
    ).annotate(
        total_sum=Sum(F('orderservice__sale_price') * F('orderservice__quantity'), output_field=models.FloatField())
    ).order_by('-total_sum')[:4]

    month_services_arr = []
    month_services_totals_arr = []
    for service in services_this_months:
        month_services_arr.append(service.name)
        month_services_totals_arr.append(Decimal(service.total_sum) if service.total_sum else Decimal(0))

    month_services_arr = json.dumps(month_services_arr).replace('&#x27;', '""').replace("]", '').replace("[", '')
    month_services_totals_arr = json.dumps(month_services_totals_arr, default=str).replace('&#x27;', '""').replace("]", '').replace("[", '')

    # Employees (exclude branch manager)
    employees = Employee.objects.filter(branch=user_branch).exclude(position="branch manager")

    # Determine cashier_cash: check if current user is cashier (public user groups are checked on public user)
    if request.user.groups.filter(name="cashier").exists():
        cashier_cash = request.user.cashier_cash
    else:
        cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=[user_branch.id], groups__name__in=['cashier']).first()
        cashier_cash = cashier.cashier_cash if cashier else Decimal(0)

    # Commissions
    commissions_qs = Commission.objects.filter(branch=user_branch)
    total_commissions = zero_if_none(commissions_qs.aggregate(sum=Sum(F('commission_amount'))).get('sum'))
    total_commissions_this_month = zero_if_none(commissions_qs.filter(date__month=now.month, date__year=now.year).aggregate(sum=Sum(F('commission_amount'))).get('sum'))
    total_commissions_today = zero_if_none(commissions_qs.filter(date__range=(shift_start, shift_end)).aggregate(sum=Sum(F('commission_amount'))).get('sum'))

    # Profit calculations
    total_profit = total_sales - total_purchases - total_incidental_purchases - total_general_expenses - total_commissions
    total_profit_this_month = total_sales_this_month - total_purchases_this_month - total_incidental_purchases_this_month - total_general_expenses_this_month - total_commissions_this_month
    total_profit_today = total_sales_today - total_purchases_today - total_incidental_purchases_today - total_general_expenses_today - total_commissions_today

    branch_credit_amount = BranchCreditProgress.objects.filter(branch=user_branch).order_by('-date').first()
    cashier_cash_amount = CashierCashProgress.objects.filter(branch=user_branch).order_by('-date').first()

    # Employee sales / commissions aggregations
    employees_sales_q = Order.objects.values('employee').filter(branch=user_branch).exclude(status="deleted")
    employees_sales = employees_sales_q.annotate(total=Sum('total_ex_vat')).order_by('-total')
    employees_sales_this_month = employees_sales_q.filter(date_created__month=now.month, date_created__year=now.year).annotate(total=Sum('total_ex_vat')).order_by('-total')
    employees_sales_today = employees_sales_q.filter(date_created__range=(shift_start, shift_end)).annotate(total=Sum('total_ex_vat')).order_by('-total')

    employees_commissions_q = Commission.objects.values('employee').filter(branch=user_branch)
    employees_commissions = employees_commissions_q.annotate(total=Sum('commission_amount'), paid=Sum('paid_amount'), remaining=Sum('remaining'))
    employees_commissions_this_month = employees_commissions_q.filter(date__month=now.month, date__year=now.year).annotate(total=Sum('commission_amount'), paid=Sum('paid_amount'), remaining=Sum('remaining'))
    employees_commissions_today = employees_commissions_q.filter(date__range=(shift_start, shift_end)).annotate(total=Sum('commission_amount'), paid=Sum('paid_amount'), remaining=Sum('remaining'))

    best_employees = employees_sales_q.annotate(total_sales=Sum('total')).order_by('-total_sales')[:1]
    best_employees_this_month = employees_sales_q.filter(date_created__month=now.month, date_created__year=now.year).annotate(total_sales=Sum('total')).order_by('-total_sales')[:1]
    best_employees_today = employees_sales_q.filter(date_created__range=(shift_start, shift_end)).annotate(total_sales=Sum('total')).order_by('-total_sales')[:1]

    total_commissions_for_today = zero_if_none(commissions_qs.filter(date__range=(shift_start, shift_end)).aggregate(sum=Sum('commission_amount')).get('sum'))
    total_paid_commissions_for_today = zero_if_none(commissions_qs.filter(date__range=(shift_start, shift_end)).aggregate(sum=Sum('paid_amount')).get('sum'))
    total_remaining_commissions_for_today = zero_if_none(commissions_qs.filter(date__range=(shift_start, shift_end)).aggregate(sum=Sum('remaining')).get('sum'))

    hours = get_hours_of_current_day(request)
    salon = getattr(request.user, "user_salon", None)
    branch_profile_incomplete = not all([
        getattr(user_branch, "street_name", ""),
        getattr(user_branch, "building_number", ""),
        getattr(user_branch, "city_name", ""),
        getattr(user_branch, "postal_code", ""),
    ])
    salon_profile_incomplete = bool(
        salon
        and (
            not getattr(salon, "logo", None)
            or not getattr(salon, "phone", "")
            or (getattr(salon, "tax_status", False) and not getattr(salon, "tax_number", ""))
            or not getattr(salon, "cr_number", "")
            or branch_profile_incomplete
        )
    )

    context = {
        'total_commissions_for_today': total_commissions_for_today,
        'total_paid_commissions_for_today': total_paid_commissions_for_today,
        'total_remaining_commissions_for_today': total_remaining_commissions_for_today,
        'current_url': current_url,
        'total_orders': total_orders,
        'total_orders_last_shift': total_orders_last_shift,
        'total_sales': total_sales,
        'total_sales_this_month': total_sales_this_month,
        'total_sales_today': total_sales_today,
        'total_credit_sales': total_credit_sales,
        'total_credit_sales_this_month': total_credit_sales_this_month,
        'total_credit_sales_today': total_credit_sales_today,
        'total_cash_sales': total_cash_sales,
        'total_cash_sales_this_month': total_cash_sales_this_month,
        'total_cash_sales_today': total_cash_sales_today,
        'sales_invoices_count': sales_invoices_count,
        'sales_invoices_count_this_month': sales_invoices_count_this_month,
        'sales_invoices_count_today': sales_invoices_count_today,
        'total_sales_last_shift': total_sales_last_shift,
        'total_cash_sales_last_shift': total_cash_sales_last_shift,
        'total_credit_sales_last_shift': total_credit_sales_last_shift,
        'total_purchases': total_purchases,
        'total_purchases_this_month': total_purchases_this_month,
        'total_purchases_today': total_purchases_today,
        'total_purchases_last_shift': total_purchases_last_shift,
        'total_incidental_purchases': total_incidental_purchases,
        'total_incidental_purchases_this_month': total_incidental_purchases_this_month,
        'total_incidental_purchases_today': total_incidental_purchases_today,
        'total_incidental_purchases_last_shift': total_incidental_purchases_last_shift,
        'total_general_expenses': total_general_expenses,
        'total_general_expenses_this_month': total_general_expenses_this_month,
        'total_general_expenses_today': total_general_expenses_today,
        'total_customers': total_customers,
        'months_names': months_names,
        'sales_chart': sales_chart,
        'purchases_chart': purchases_chart,
        'current_month_sales_chart': current_month_sales_chart,
        'current_month_purchases_chart': current_month_purchases_chart,
        'current_month_days': current_month_days,
        'user': request.user.username,
        'cashier_cash': cashier_cash,
        'cashiers': cashiers,
        'services_arr': services_arr,
        'services_totals_arr': services_totals_arr,
        'month_services_arr': month_services_arr,
        'month_services_totals_arr': month_services_totals_arr,
        'employees': employees,
        'shift': shift,
        'shift_status': shift_status,
        'total_profit': total_profit,
        'total_profit_this_month': total_profit_this_month,
        'total_profit_today': total_profit_today,
        'branch_credit_amount': branch_credit_amount,
        'cashier_cash_amount': cashier_cash_amount,
        'employees_sales': employees_sales,
        'employees_sales_this_month': employees_sales_this_month,
        'employees_sales_today': employees_sales_today,
        'employees_commissions': employees_commissions,
        'employees_commissions_this_month': employees_commissions_this_month,
        'employees_commissions_today': employees_commissions_today,
        'best_employees': best_employees,
        'best_employees_this_month': best_employees_this_month,
        'best_employees_today': best_employees_today,
        'today': now,
        'salon_profile_incomplete': salon_profile_incomplete,
    }

    return render(request, 'cashier/index.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager','cashier'])
def employees(request):
    user_branches = Branch.objects.get(id=request.session['branch_id'])

    employees_qs = (
        Employee.objects
        .filter(branch=user_branches)
        .order_by('-id')
    )

    # Pagination
    paginator = Paginator(employees_qs, 15)  # 50 rows per page
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'employees': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'employees/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def create_employee(request):
    form = EmployeeForm(user=request.user)

    # MINIMAL change: use branch_id
    branch = Branch.objects.get(id=request.session['branch_id'])

    if request.method == "POST":
        form = EmployeeForm(request.POST, user=request.user)
        if form.is_valid():
            employee = form.save(commit=False)

            # REMOVE (important): employee.salon = request.user.salon
            # In multi-tenant this is handled by schema, not FK

            employee.branch = branch

            if employee.position == "branch manager":
                employees = Employee.objects.filter(branch=branch, position="branch manager")
                if employees:
                    messages.success(request, _("branch can only have one branch manager"))
                    return redirect("employees")

            employee.save()
            messages.success(request, _("employee added successfully"))
            return redirect("employees")
    else:
        context = {
            'form': form
        }
        return render(request, 'employees/create.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager','cashier'])
def update_employee(request, pk):
    employee = Employee.objects.get(id=pk)
    form = EmployeeForm(user=request.user, instance=employee)

    # MINIMAL change: use branch_id
    branch = Branch.objects.get(id=request.session['branch_id'])

    # Reusable permission check
    deny = check_branch_access(request, employee)
    if deny:
        return deny

    if request.method == "POST":
        form = EmployeeForm(request.POST, user=request.user, instance=employee)

        if form.is_valid():
            employee = form.save(commit=False)

            # No employee.salon assignment — tenant schema handles this

            if employee.position == "branch manager":
                employees = Employee.objects.filter(
                    branch=branch,
                    position="branch manager"
                ).exclude(id=employee.id)

                if employees:
                    messages.success(request, _("branch can only have one branch manager"))
                    return redirect("employees")

            employee.save()
            messages.success(request, _("employee updated successfully"))
            return redirect("employees")

    else:
        context = {
            'form': form
        }
        return render(request, 'employees/update.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def delete_employee(request, pk):
    employee = Employee.objects.get(id=pk)
            # Reusable permission check
    # =======================
    deny = check_branch_access(request, employee)
    if deny: return deny
    if request.method == "POST":
        employee.delete()
        messages.success(request, _("employee deleted successfully"))
        return redirect("employees")


    context = {
        'employee' : employee
    }
    return render(request, 'employees/delete_confirm.html', context)


    #------------------------------------------------------------services views--------------------------------------------------------------------------

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='services')
def services(request):
    branch = Branch.objects.get(id=request.session['branch_id'])

    services_qs = Service.objects.filter(branch=branch).order_by('-id')

    paginator = Paginator(services_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'services': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'services/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='services')
@cache_control(no_cache=True, must_revalidate=True, no_store=True)
def create_service(request):
    # form = ServiceForm(user=request.user)
    branch= Branch.objects.get(id=request.session['branch_id'])

    if request.method == "POST":
        service = Service()
        service.name = request.POST.get('service_name')
        service.image = Image.objects.get(id=request.POST.get('service_image'))
        service.price = request.POST.get('service_price')
        # service.salon = request.user.salon
        service.branch = branch
        service.duration = request.POST.get('service_duration')
        service.save()
        messages.success(request, _("service added successfully"))
        return redirect("services")
    else:
        service_images = Image.objects.all()
        context = {
            'service_images':service_images
        }
        return render(request, 'services/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='services')
def update_service(request, pk):
        service = Service.objects.get(id=pk)
            # Reusable permission check
    # =======================
        deny = check_branch_access(request, service)
        if deny: return deny
        images = Image.objects.all()
        # form = ServiceForm(user = request.user, instance=service)

        if request.method == "POST":
            # if form.is_valid:
                # form = ServiceForm(request.POST,user = request.user, instance=service)
                # service= form.save(commit= False)
            service.name = request.POST.get('service_name')
            service.image = Image.objects.get(id=request.POST.get('service_image'))
            service.price = request.POST.get('service_price')
            service.duration = request.POST.get('service_duration')
            # service.salon = request.user.salon
            # service.branch = branch
            service.save()
            messages.success(request, _("service updated successfully"))
            return redirect("services")
        else:
            context = {
                    'service':service,
                    'images':images
                }
            return render(request, 'services/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='services')
def delete_service(request, pk):
    service = Service.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, service)
    if deny: return deny
    if request.method == "POST":
        service.delete()
        messages.success(request, _("service deleted successfully"))
        return redirect("services")


    context = {
        'service' : service
    }
    return render(request, 'services/delete_confirm.html', context)



    #------------------------------------------------------------products views--------------------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products')
def products(request):
    products_qs = Product.objects.filter(branch=request.session['branch_id']).order_by('-id')

    paginator = Paginator(products_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'products/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products')
def create_product(request):
    form = ProductForm()
    branch= Branch.objects.get(id=request.session['branch_id'])

    if request.method == "POST":
        form = ProductForm(request.POST,request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            # product.salon = request.user.salon
            product.branch = branch
            product.save()
            messages.success(request, _("product added successfully"))
            return redirect("products")
    else:
        context = {
            'form':form
        }
        return render(request, 'products/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products')
def update_product(request, pk):
    product = Product.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, product)
    if deny: return deny

    form = ProductForm(instance=product)

    if request.method == "POST":
        if form.is_valid:
            form = ProductForm(request.POST,request.FILES, instance=product)
            product= form.save(commit=False)
            product.save()
            messages.success(request, _("product updated successfully"))
            return redirect("products")
        else:
            messages.success(request, _("product not updated"))
            return redirect("products")
    else:
        context = {
                'form':form
            }
        return render(request, 'products/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products')
def delete_product(request, pk):
    product = Product.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, product)
    if deny: return deny
    if request.method == "POST":
        product.delete()
        messages.success(request, _("product deleted successfully"))
        return redirect("products")


    context = {
        'product' : product
    }
    return render(request, 'products/delete_confirm.html', context)


#------------------------------------------------------------incidental products views--------------------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_products')
def incidental_products(request):
    # user_branches = Branch.objects.filter(customuser=request.user)
    products = IncidentalProduct.objects.filter(branch=request.session['branch_id'])
    current_url = resolve(request.path_info).url_name
    context = {
        'products':products,
        'current_url':current_url,
    }
    return render(request, 'incidental_products/index.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_products')
def create_incidental_product(request):
    form = IncidentalProductForm(user=request.user)
    branch= Branch.objects.get(id=request.session['branch_id'])

    if request.method == "POST":
        form = IncidentalProductForm(request.POST, user=request.user)
        if form.is_valid:
            product = form.save(commit=False)
            # product.salon = request.user.salon
            product.branch = branch
            product.save()
            messages.success(request, _("product added successfully"))
            return redirect("incidental_products")
    else:
        context = {
            'form':form
        }
        return render(request, 'incidental_products/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_products')
def update_incidental_product(request, pk):
        product = IncidentalProduct.objects.get(id=pk)

        # Reusable permission check
    # =======================
        deny = check_branch_access(request, product)
        if deny: return deny
        form = IncidentalProductForm(user = request.user, instance=product)

        if request.method == "POST":
            if form.is_valid:
                form = IncidentalProductForm(request.POST,user = request.user, instance=product)
                product= form.save(commit= False)
                product.save()
                messages.success(request, _("product updated successfully"))
                return redirect("incidental_products")
        else:
            context = {
                    'form':form
                }
            return render(request, 'incidental_products/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_products')
def delete_incidental_product(request, pk):
    product = IncidentalProduct.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, product)
    if deny: return deny
    if request.method == "POST":
        product.delete()
        messages.success(request, _("product deleted successfully"))
        return redirect("incidental_products")


    context = {
        'product' : product
    }
    return render(request, 'incidental_products/delete_confirm.html', context)
    #------------------------------------------------------------customers views--------------------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='customers')
def customers(request):
    user_branch = request.session['branch_id']
    customer_filter = request.GET.get("segment", ALL_CUSTOMERS_FILTER)
    if customer_filter not in CRM_CUSTOMER_FILTERS:
        customer_filter = ALL_CUSTOMERS_FILTER
    search_query = (request.GET.get("q") or "").strip()

    customers_qs = get_crm_customers(user_branch, customer_filter=customer_filter)
    if search_query:
        customers_qs = customers_qs.filter(
            Q(name__icontains=search_query)
            | Q(phone__icontains=search_query)
            | Q(tags__icontains=search_query)
        )

    # Pagination
    paginator = Paginator(customers_qs, 15)  # 50 customers per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    pagination_query = urlencode({
        key: value
        for key, value in {
            "segment": customer_filter,
            "q": search_query,
        }.items()
        if value
    })

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'customers': page_obj.object_list,
        'current_url': current_url,
        'customer_filter': customer_filter,
        'customer_search': search_query,
        'pagination_query': pagination_query,
        'customer_filters': {
            'all': ALL_CUSTOMERS_FILTER,
            'vip': VIP_CUSTOMERS_FILTER,
            'inactive_30': INACTIVE_CUSTOMERS_FILTER,
            'active_30': ACTIVE_CUSTOMERS_FILTER,
            'high_spenders': HIGH_SPENDERS_FILTER,
            'follow_up': FOLLOW_UP_FILTER,
        },
        'segment_counts': crm_segment_counts(user_branch),
    }
    return render(request, 'customers/index.html', context)


def _customer_allowed_for_branch(request, customer):
    branch_id = request.session.get("branch_id")
    if not branch_id or not customer.branch.filter(id=branch_id).exists():
        return HttpResponse(_("You are not allowed to access this customer's data."), status=403)
    return None


def _customer_whatsapp_link(phone):
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if digits.startswith("05") and len(digits) == 10:
        digits = "966" + digits[1:]
    elif digits.startswith("5") and len(digits) == 9:
        digits = "966" + digits
    if not digits:
        return ""
    return "https://wa.me/%s" % digits


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'], allowed_perm='customers')
def customer_profile(request, pk):
    customer = get_object_or_404(Customer, id=pk)
    deny = _customer_allowed_for_branch(request, customer)
    if deny:
        return deny

    user_branch = request.session.get("branch_id")
    orders_qs = Order.objects.filter(customer=customer, branch_id=user_branch).exclude(status="deleted").order_by("-date_created")
    completed_bookings_qs = Bookings.objects.filter(customer=customer, branch_id=user_branch, status=True).order_by("-appointment_date")
    # A completed salon visit is represented by a real, non-deleted sales
    # invoice. Some legacy visits were created directly at the POS without a
    # booking, so counting bookings made the customer list/profile show zero.
    total_visits = orders_qs.count()
    total_spend = orders_qs.aggregate(total=Sum("total")).get("total") or Decimal("0")
    avg_spend = total_spend / total_visits if total_visits else Decimal("0")
    last_order = orders_qs.first()

    service_stats = (
        OrderService.objects
        .filter(order__customer=customer, order__branch_id=user_branch)
        .values("service_name", "service__name")
        .annotate(total=Count("id"))
        .order_by("-total")
        .first()
    )
    favorite_service = ""
    if service_stats:
        favorite_service = service_stats.get("service_name") or service_stats.get("service__name") or ""

    try:
        booking_qs = (
            Bookings.objects
            .filter(customer=customer, branch_id=user_branch)
            .select_related("employee")
            .prefetch_related("bookingservice_set__service")
            .order_by("-appointment_date", "-schedule_start")
        )
    except Exception:
        booking_qs = []

    recent_orders = orders_qs.prefetch_related("orderservice_set__service", "orderproduct_set__product")[:8]
    recent_bookings = booking_qs[:8] if hasattr(booking_qs, "__getitem__") else []
    last_booking = booking_qs.first() if hasattr(booking_qs, "first") else None
    last_visit_date = (
        timezone.localtime(last_order.date_created).date()
        if last_order and last_order.date_created
        else None
    )
    days_since_last_visit = (timezone.now().date() - last_visit_date).days if last_visit_date else None

    tag_list = [tag.strip() for tag in (customer.tags or "").split(",") if tag.strip()]
    is_vip = customer.customer_level == Customer.VIP or total_spend >= Decimal("2500")

    context = {
        "customer": customer,
        "total_visits": total_visits,
        "total_spend": total_spend,
        "avg_spend": avg_spend,
        "favorite_service": favorite_service,
        "recent_orders": recent_orders,
        "recent_bookings": recent_bookings,
        "last_visit_date": last_visit_date,
        "days_since_last_visit": days_since_last_visit,
        "tag_list": tag_list,
        "is_vip": is_vip,
        "whatsapp_link": _customer_whatsapp_link(customer.phone),
    }
    return render(request, "customers/profile.html", context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='customers')
def create_customer(request):
    form = CustomerForm(user=request.user)
    branch= Branch.objects.get(id=request.session['branch_id'])

    if request.method == "POST":
        form = CustomerForm(request.POST, user=request.user)
        if form.is_valid():
            customer = form.save(commit=False)
            user_existing = Customer.objects.filter(phone=customer.phone).count()
            if user_existing < 1:
                customer.save()
                customer.branch.add(branch)
                saved_customer = customer
            else:
                existing_customer=Customer.objects.filter(phone=customer.phone).first()
                existing_customer.branch.add(branch)
                if not existing_customer.notes and customer.notes:
                    existing_customer.notes = customer.notes
                if not existing_customer.tags and customer.tags:
                    existing_customer.tags = customer.tags
                existing_customer.customer_level = customer.customer_level or existing_customer.customer_level
                existing_customer.save()
                saved_customer = existing_customer

            if request.is_ajax():
                return JsonResponse({'customer_name': saved_customer.name, 'customer_id': saved_customer.id, 'customer_phone': saved_customer.phone})
            else:
                messages.success(request, _("customer added successfully"))
                return redirect("customer_profile", pk=saved_customer.id)
    else:
        context = {
            'form':form
        }
        return render(request, 'customers/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='customers')
def update_customer(request, pk):
    customer = Customer.objects.get(id=pk)
    deny = _customer_allowed_for_branch(request, customer)
    if deny:
        return deny

    form = CustomerForm(user=request.user, instance=customer)
    if request.method == "POST":
        form = CustomerForm(request.POST, user=request.user, instance=customer)
        if form.is_valid():
            customer = form.save(commit=False)
            customer.save()
            messages.success(request, _("customer updated successfully"))
            return redirect("customer_profile", pk=customer.id)

    context = {
        'form': form,
        'customer': customer,
    }
    return render(request, 'customers/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='customers')
def delete_customer(request, pk):
    customer = Customer.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = _customer_allowed_for_branch(request, customer)
    if deny: return deny
    if request.method == "POST":
        customer.delete()
        messages.success(request, _("customer deleted successfully"))
        return redirect("customers")


    context = {
        'customer' : customer
    }
    return render(request, 'customers/delete_confirm.html', context)


    #------------------------------------------------------------providers views--------------------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='service_providors')
def providers(request):
    providers_qs = Provider.objects.all().order_by('-id')

    paginator = Paginator(providers_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'providers': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'providers/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='service_providors')
def create_provider(request):
    form = ProviderForm(user=request.user)

    if request.method == "POST":
        form = ProviderForm(request.POST, user=request.user)
        if form.is_valid:
            provider = form.save(commit=False)
            # provider.salon = request.user.salon
            provider.save()
            if request.is_ajax():
                return JsonResponse({'provider_name':provider.name,'provider_id':provider.id,'provider_phone':provider.phone})
            else:
                messages.success(request, _("provider added successfully"))
                return redirect("providers")

    else:
        context = {
            'form':form
        }
        return render(request, 'providers/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='service_providors')
def update_provider(request, pk):
        provider = Provider.objects.get(id=pk)
        # Reusable permission check
    # =======================
        deny = check_branch_access(request, provider)
        if deny: return deny
        form = ProviderForm(user = request.user, instance=provider)

        if request.method == "POST":
            if form.is_valid:
                form = ProviderForm(request.POST,user = request.user, instance=provider)
                provider= form.save(commit= False)
                provider.save()
                messages.success(request, _("provider updated successfully"))
                return redirect("providers")
        else:
            context = {
                    'form':form
                }
            return render(request, 'providers/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='service_providors')
def delete_provider(request, pk):
    provider = Provider.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, provider)
    if deny: return deny
    if request.method == "POST":
        provider.delete()
        messages.success(request, _("provider deleted successfully"))
        return redirect("providers")


    context = {
        'provider' : provider
    }
    return render(request, 'providers/delete_confirm.html', context)



#------------------------------------------------------------purchases views--------------------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products_purchases')
def purchases(request):
    purchases_qs = Purchase.objects.filter(
        branch=request.session['branch_id']
    ).order_by('-id')

    paginator = Paginator(purchases_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'purchases': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'purchases/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products_purchases')
@transaction.atomic
def create_purchase(request):
    # user_salon = Salon.objects.get(customuser = request.user)
    user_branch = Branch.objects.get(id = request.session['branch_id'])
    providers = Provider.objects.all()
    products = Product.objects.filter(branch = user_branch)

#----------------------------------------------------------------------------------------------------------------------
    products_final=[]
    discount_per_item=0
    length =0
    if request.method == "POST":
        products = request.POST.getlist('products-list[]')
        products_str = json.dumps(products).replace("\"{", "{").replace("}\"", "}").replace("\\","") #convert list to a string
        products_final = json.loads(products_str) #convert string to dict of objects (order products)

        purchase = Purchase()
        purchase.branch = user_branch
        purchase.provider = Provider.objects.get(id=request.POST.get('provider'))
        # purchase.salon = user_salon
        if request.POST.get('discount'):
            purchase.discount = request.POST.get('discount')
        purchase.total = Decimal(request.POST.get('total'))

        if request.POST.get('vat'):
            purchase_total = Decimal(purchase.total) - Decimal(request.POST.get('vat'))
        else:
            purchase_total = Decimal(purchase.total)
        purchase.total_ex_vat = purchase_total
        purchase.user = request.user

        if request.POST.get('discount'):
            purchase.discount = request.POST.get('discount')

        if request.POST.get('vat') and Decimal(request.POST.get('vat')) > 0:
            purchase.vat_amount = request.POST.get('vat')

        purchase.vat_status = request.POST.get('vat_status')

        if request.POST.get('discount'):
            length = len(products_final)
            discount_per_item = float(request.POST.get('discount')) / length
            purchase.total = Decimal(request.POST.get('total')) - Decimal(request.POST.get('discount'))
        purchase.save()
        if products_final:
            for product_item in products_final:
                product = Product.objects.get(id=product_item['id'])
                purchase_price = float(product_item['product_price']) - discount_per_item
                quantity = product_item['quantity']
                purchase.product.add(product,through_defaults={'quantity': quantity,'price':purchase_price,'product_name':product.name})
        request.user.cashier_cash -= Decimal(purchase.total)
        request.user.save()

        # messages.success(request, _("order saved successfully"))
        messages.success(request, purchase.id)
        # return get_invoice(request,pk=order.id)
        return redirect("purchases")


#----------------------------------------------------------------------------------------------------------------------
    provider_form = ProviderForm(user=request.user)
    context = {
        'providers':providers,
        'products':products,
        'provider_form':provider_form
    }
    return render(request, 'purchases/create.html', context)

@login_required(login_url='/members/login_user')
def update_purchase(request, pk):
     pass
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products_purchases')
def delete_purchase(request, pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    purchase = Purchase.objects.filter(branch=user_branch).get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, purchase)
    if deny: return deny
    if request.user.groups.filter(name="cashier").exists():
        user = request.user
        user.cashier_cash = Decimal(user.cashier_cash) + Decimal(purchase.total)
        user.save()
    else:
        cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=user_branch.id).filter(groups__name__in=['cashier']).first()
        if cashier is not None:
            cashier.cashier_cash = Decimal(cashier.cashier_cash) + Decimal(purchase.total)
            cashier.save()
    purchase.delete()
    return redirect('purchases')

#------------------------------------------------------------incidental purchases view----------------------------------------------------------------

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_purchases')
def incidental_purchases(request):
    purchases_qs = IncidentalPurchase.objects.filter(
        branch=request.session['branch_id']
    ).order_by('-id')

    paginator = Paginator(purchases_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'purchases': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'incidental_purchases/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_purchases')
@transaction.atomic
def create_incidental_purchase(request):
    # user_salon = Salon.objects.get(customuser = request.user)
    user_branch = Branch.objects.get(id = request.session['branch_id'])
    providers = Provider.objects.all()
    products = IncidentalProduct.objects.filter(branch = user_branch)

#----------------------------------------------------------------------------------------------------------------------
    products_final=[]
    discount_per_item=0
    length =0
    if request.method == "POST":
        products = request.POST.getlist('products-list[]')
        products_str = json.dumps(products).replace("\"{", "{").replace("}\"", "}").replace("\\","") #convert list to a string
        products_final = json.loads(products_str) #convert string to dict of objects (order products)

        purchase = IncidentalPurchase()
        purchase.branch = user_branch
        purchase.provider = Provider.objects.get(id=request.POST.get('provider'))
        # purchase.salon = user_salon
        if request.POST.get('discount'):
            purchase.discount = request.POST.get('discount')
        purchase.total = request.POST.get('total')

        if request.POST.get('vat'):
            purchase_total = Decimal(purchase.total) - Decimal(request.POST.get('vat'))
        else:
            purchase_total = Decimal(purchase.total)
        purchase.total_ex_vat = purchase_total
        purchase.user = request.user

        if request.POST.get('discount'):
            purchase.discount = request.POST.get('discount')

        if request.POST.get('vat') and Decimal(request.POST.get('vat')) > 0:
            purchase.vat_amount = request.POST.get('vat')

        purchase.vat_status = request.POST.get('vat_status')

        if request.POST.get('discount'):
            length = len(products_final)
            discount_per_item = float(request.POST.get('discount')) / length
            purchase.total = Decimal(request.POST.get('total')) - Decimal(request.POST.get('discount'))
        purchase.save()
        if products_final:
            for product_item in products_final:
                product = IncidentalProduct.objects.get(id=product_item['id'])
                purchase_price = float(product_item['product_price']) - discount_per_item
                quantity = product_item['quantity']
                purchase.product.add(product,through_defaults={'quantity': quantity,'price':purchase_price,'product_name':product.name})
        request.user.cashier_cash -=  Decimal(purchase.total)
        request.user.save()

        # messages.success(request, _("order saved successfully"))
        messages.success(request, purchase.id)
        # return get_invoice(request,pk=order.id)
        return redirect("incidental_purchases")


#----------------------------------------------------------------------------------------------------------------------
    provider_form = ProviderForm(user=request.user)
    context = {
        'providers':providers,
        'products':products,
        'provider_form':provider_form,
    }
    return render(request, 'incidental_purchases/create.html', context)

@login_required(login_url='/members/login_user')
def update_incidental_purchase(request, pk):
     pass
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='incidental_purchases')
def delete_incidental_purchase(request, pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    purchase = IncidentalPurchase.objects.filter(branch=user_branch).get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, purchase)
    if deny: return deny
    if request.user.groups.filter(name="cashier").exists():
        user = request.user
        user.cashier_cash = Decimal(user.cashier_cash) + Decimal(purchase.total)
        user.save()
    else:
        cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=user_branch.id).filter(groups__name__in=['cashier']).first()
        if cashier is not None:
            cashier.cashier_cash = Decimal(cashier.cashier_cash) + Decimal(purchase.total)
            cashier.save()
    purchase.delete()
    return redirect('incidental_purchases')
    pass


#------------------------------------------------------------orders views--------------------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='sales_invoices')
def orders(request):
    last_shift = Shift.objects.filter(branch=request.session['branch_id']).last()
    start_datetime = last_shift.start_at
    end_datetime = last_shift.end_at if last_shift.end_at else datetime.now()

    orders_qs = (
        Order.objects
        .filter(branch=request.session['branch_id'])
        .exclude(status="deleted")
        .filter(date_created__range=(start_datetime, end_datetime))
        .order_by('-date_created')
    )

    # -----------------------------
    # PAGINATION
    # -----------------------------
    paginator = Paginator(orders_qs, 100)  # 50 rows per page
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    invoices_count = orders_qs.aggregate(count=Count('id')).get('count')
    total_vat = orders_qs.aggregate(sum=Sum('vat_amount')).get('sum')
    total_discount = orders_qs.aggregate(sum=Sum('discount')).get('sum')
    total_commissions = orders_qs.aggregate(sum=Sum('employee_commission')).get('sum')
    total_sales = orders_qs.aggregate(sum=Sum('total')).get('sum')

    cash_total_orders = orders_qs.aggregate(
        sum=Sum(Case(
            When(payment_method="cash", then=F("total_ex_vat") - F('tips')),
            default=0,
            output_field=FloatField()
        ))
    ).get('sum') or 0

    cash_total_tips = orders_qs.aggregate(
        sum=Sum(Case(
            When(tips_payment_method="cash", then=F("tips")),
            default=0,
            output_field=FloatField()
        ))
    ).get('sum') or 0

    total_cash = cash_total_orders + cash_total_tips

    online_total_orders = orders_qs.aggregate(
        sum=Sum(Case(
            When(payment_method="online", then=F("total_ex_vat") - F('tips')),
            default=0,
            output_field=FloatField()
        ))
    ).get('sum') or 0

    online_total_tips = orders_qs.aggregate(
        sum=Sum(Case(
            When(tips_payment_method="online", then=F("tips")),
            default=0,
            output_field=FloatField()
        ))
    ).get('sum') or 0

    total_credit = online_total_orders + online_total_tips

    current_url = resolve(request.path_info).url_name

    cash_tips = orders_qs.filter(tips_payment_method="cash").aggregate(sum=Sum('tips')).get('sum')
    credit_tips = orders_qs.filter(tips_payment_method="online").aggregate(sum=Sum('tips')).get('sum')

    context = {
        'page_obj': page_obj,
        'orders': page_obj.object_list,

        'invoices_count': invoices_count,
        'total_vat': total_vat,
        'total_discount': total_discount,
        'total_commissions': total_commissions,
        'total_sales': total_sales,

        'current_url': current_url,
        'total_cash': total_cash,
        'total_credit': total_credit,
        'cash_tips': cash_tips,
        'credit_tips': credit_tips,
    }

    return render(request, 'orders/index.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='sales_invoices')
def deleted_orders(request):
    branch_id = request.session['branch_id']

    # Base queryset (deleted orders only)
    deleted_qs = (
        Order.objects
        .filter(branch=branch_id)
        .filter(status="deleted")
        .order_by('-date_created')
    )

    # -----------------------------
    # PAGINATION
    # -----------------------------
    paginator = Paginator(deleted_qs, 15)  # 50 rows per page
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # -----------------------------
    # AGGREGATES (optimized)
    # -----------------------------
    invoices_count = deleted_qs.aggregate(count=Count('id')).get('count')
    total_vat = deleted_qs.aggregate(sum=Sum('vat_amount')).get('sum')
    total_discount = deleted_qs.aggregate(sum=Sum('discount')).get('sum')
    total_commissions = deleted_qs.aggregate(sum=Sum('employee_commission')).get('sum')
    total_sales = deleted_qs.aggregate(sum=Sum('total')).get('sum')

    total_cash = deleted_qs.filter(payment_method="cash").aggregate(sum=Sum('total')).get('sum')
    total_credit = deleted_qs.filter(payment_method="online").aggregate(sum=Sum('total')).get('sum')

    cash_tips = deleted_qs.filter(tips_payment_method="cash").aggregate(sum=Sum('tips')).get('sum')
    credit_tips = deleted_qs.filter(tips_payment_method="online").aggregate(sum=Sum('tips')).get('sum')

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'orders': page_obj.object_list,

        'invoices_count': invoices_count,
        'total_vat': total_vat,
        'total_discount': total_discount,
        'total_commissions': total_commissions,
        'total_sales': total_sales,

        'total_cash': total_cash,
        'total_credit': total_credit,
        'cash_tips': cash_tips,
        'credit_tips': credit_tips,

        'current_url': current_url,
    }

    return render(request, 'orders/deleted_orders.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='pos')
@transaction.atomic
def create_order(request,from_booking=False):
    products_final=[]
    services_final=[]
    discount_per_item=0
    length =0
    employee_commission =0
    representative_employee_commission =0
    branch_manager_commission = 0
    branch= Branch.objects.get(id=request.session['branch_id'])
    branch_manager = Employee.objects.filter(branch=branch).filter(position="branch manager").first()

    if request.method == "POST":
        products = request.POST.getlist('products-list[]')
        products_str = json.dumps(products).replace("\"{", "{").replace("}\"", "}").replace("\\","") #convert list to a string
        products_final = json.loads(products_str) #convert string to dict of objects (order products)


        services = request.POST.getlist('services-list[]')
        services_str = json.dumps(services).replace("\"{", "{").replace("}\"", "}").replace("\\","") #convert list to a string
        services_final = json.loads(services_str) #convert string to dict of objects (order services)


        order = Order()
        order.employee = Employee.objects.get(id = request.POST.get('employee'))

        if request.POST.get('rep-employee'):
            representative_employee = Employee.objects.get(id = request.POST.get('rep-employee'))
            order.representative_employee = Employee.objects.get(id = request.POST.get('rep-employee'))
        else:
            representative_employee = None

        if(request.POST.get('customer')):
            order.customer = Customer.objects.get(id = request.POST.get('customer'))
        order.total = request.POST.get('total')
        if request.POST.get('vat'):
            order_total = Decimal(order.total) - Decimal(request.POST.get('vat'))
        else:
            order_total = Decimal(order.total)

        # Check order is created from bookings
        if not 'is_booking' in request.POST:
            order.is_booking = '0'
        else:
            order.is_booking = '1'

        order.total_ex_vat = order_total

        order.payment_method = request.POST.get('payment_method')
        if request.POST.get('discount'):
            discount_amount = request.POST.get('discount')
            order.discount = request.POST.get('discount')
        else:
            discount_amount = 0
        order.user = request.user
        # order.salon = request.user.salon
        order.branch = branch
        if request.POST.get('vat') and Decimal(request.POST.get('vat')) > 0:
            order.vat_amount = request.POST.get('vat')
            vat_amount = request.POST.get('vat')
        else:
            vat_amount = 0

        if request.POST.get('discount'):
            length = len(products_final) + len(services_final)
            discount_per_item = float(request.POST.get('discount')) / length
            # order.total = Decimal(request.POST.get('total')) - Decimal(request.POST.get('discount'))

        if request.POST.get('tips'):
            order_total = Decimal(order_total) + Decimal(request.POST.get('tips'))
            order.total_ex_vat = order_total
            order.total = Decimal(request.POST.get('total')) + Decimal(request.POST.get('tips'))
            order.tips = request.POST.get('tips')
            order.tips_payment_method = request.POST.get('tips_payment_method')

        # order.total = order_total


        if request.POST.get('payment_method') == 'cash':
            # request.user.cashier_cash += Decimal(request.POST.get('total'))
            request.user.cashier_cash += Decimal(order.total)
            if request.POST.get('tips_payment_method') == 'online':
                if request.POST.get('tips'):
                    request.user.cashier_cash -= Decimal(request.POST.get('tips'))
        else:
            if request.POST.get('tips_payment_method') == 'cash':
                if request.POST.get('tips'):
                    request.user.cashier_cash += Decimal(request.POST.get('tips'))


            request.user.save()
        if order.employee.deal_type == "only commission" or order.employee.deal_type == "salary and commission":
            if order.employee.commission_type == "fixed commission":
                if request.POST.get('tips'):
                    tips_amount = request.POST.get('tips')
                else:
                    tips_amount = 0
                # employee_commission = round((Decimal(order_total) - Decimal(vat_amount)) * Decimal(order.employee.fixed_commission) / 100,2)
                employee_commission = round((Decimal(order.total_ex_vat)) * Decimal(order.employee.fixed_commission) / 100,2)
                # if request.POST.get('tips') and Decimal(request.POST.get('tips')) > 0:
                #     if request.POST.get('tips_payment_method') != request.POST.get('payment_method'):
                #         employee_commission = employee_commission + round(Decimal(request.POST.get('tips')) * Decimal(order.employee.fixed_commission) / 100,2)
                order.employee_commission = employee_commission
        if branch_manager:
            if branch_manager.deal_type == "only commission" or branch_manager.deal_type == "salary and commission":
                branch_manager_commission = round((Decimal(order.total_ex_vat)) * Decimal(branch_manager.fixed_commission) / 100,2)
                order.branch_manager_commission = branch_manager_commission


        if representative_employee is not None:
            if representative_employee.deal_type == "only commission" or representative_employee.deal_type == "salary and commission":
                representative_employee_commission = round((Decimal(order.total_ex_vat)) * Decimal(representative_employee.fixed_commission) / 100,2)
                order.representative_commission = representative_employee_commission

        shift = Shift.objects.filter(branch=branch).last()
        order.shift = shift

        order_before = Order.objects.filter(branch = branch).filter(shift=shift).last()
        if order_before:
            if order_before.order_number is not None:
                new_order_number = order_before.order_number + 1
            else:
                new_order_number = 1
        else:
            new_order_number = 1
        order.order_number = new_order_number
        # if employee_commission:
        order.profit = Decimal(order.total) - Decimal(vat_amount) - Decimal(employee_commission) - Decimal(branch_manager_commission) - Decimal(representative_employee_commission)
        # else:
            # order.profit = Decimal(order.total) - Decimal(vat_amount)
        order.save()


        # update booking set status = 1
        if 'is_booking' in request.POST:
            booking_id = request.POST.get('booking_id')
            booking = Bookings.objects.get(id=booking_id)
            booking.status = '1'
            booking.save()
            emp_booking = EmployeeSchedules.objects.get(id=booking.emp_block_id)
            try:
                emp_booking.delete()
            except ObjectDoesNotExist:
                pass
# ---------------------------------------------------------------------employee commission calculation--------------------------------------------------------------------
        if order.employee.deal_type == "only commission" or order.employee.deal_type == "salary and commission":
            if order.employee.commission_type == "fixed commission":
                last_shift_date = Shift.objects.filter(branch=branch).last()
                try:
                    # today = date.today()
                    current_commission_amount = Commission.objects.get(employee=order.employee,date__range=(last_shift_date.start_at,datetime.now() ))
                except Commission.DoesNotExist:
                    current_commission_amount = None

                try:
                    # today = date.today()
                    current_commission_amount_archive = CommissionArchive.objects.get(employee=order.employee,date__range=(last_shift_date.start_at,datetime.now() ))
                except CommissionArchive.DoesNotExist:
                    current_commission_amount_archive = None

                if(current_commission_amount):
                    employee_commission = round((Decimal(order.total_ex_vat)) * Decimal(order.employee.fixed_commission) / 100,2)
                    # current_commission_amount_value = current_commission_amount.commission_amount
                    current_commission_amount.commission_amount=round(Decimal(current_commission_amount.commission_amount) + Decimal(employee_commission),2)
                    # current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) + Decimal(current_commission_amount.paid_amount),2)
                    current_commission_amount.remaining=round(Decimal(current_commission_amount.remaining) + Decimal(employee_commission),2)
                    current_commission_amount.shift = shift
                    current_commission_amount.save()


                    # current_commission_archive_amount_value = current_commission_amount_archive.commission_amount
                    current_commission_amount_archive.commission_amount=round(Decimal(current_commission_amount_archive.commission_amount) + Decimal(employee_commission),2)
                    current_commission_amount_archive.remaining=round(Decimal(current_commission_amount_archive.remaining) + Decimal(employee_commission),2)
                    current_commission_amount_archive.shift = shift
                    current_commission_amount_archive.save()

                else:
                    # employee_commission = round(Decimal(order_total) * Decimal(order.employee.fixed_commission) / 100,2)
                    commission = Commission()
                    commission.commission_amount = employee_commission
                    commission.paid_amount = 0
                    commission.remaining = employee_commission
                    commission.employee = order.employee
                    commission.order = order
                    commission.branch = branch
                    commission.shift = shift
                    commission.save()

                    commission_archive = CommissionArchive()
                    commission_archive.commission_amount = employee_commission
                    commission_archive.paid_amount = 0
                    commission_archive.remaining = employee_commission
                    commission_archive.employee = order.employee
                    commission_archive.order = order
                    commission_archive.branch = branch
                    commission_archive.shift = shift
                    commission_archive.commission = commission
                    commission_archive.save()

# ---------------------------------------------------------------------employee (branch manager) commission calculation--------------------------------------------------------------------
        branch_manager = Employee.objects.filter(branch=branch).filter(position="branch manager").first()
        if branch_manager:
            if branch_manager.deal_type == "only commission" or branch_manager.deal_type == "salary and commission":
                if branch_manager.commission_type == "fixed commission":
                    last_shift_date = Shift.objects.filter(branch=branch).last()
                    try:
                        # today = date.today()
                        current_commission_amount = Commission.objects.get(employee=branch_manager,date__range=(last_shift_date.start_at,datetime.now() ))
                    except Commission.DoesNotExist:
                        current_commission_amount = None

                    try:
                        # today = date.today()
                        current_commission_amount_archive = CommissionArchive.objects.get(employee=branch_manager,date__range=(last_shift_date.start_at,datetime.now() ))
                    except CommissionArchive.DoesNotExist:
                        current_commission_amount_archive = None

                    if(current_commission_amount):
                        employee_commission = round((Decimal(order.total_ex_vat)) * Decimal(branch_manager.fixed_commission) / 100,2)
                        # current_commission_amount_value = current_commission_amount.commission_amount
                        current_commission_amount.commission_amount=round(Decimal(current_commission_amount.commission_amount) + Decimal(employee_commission),2)
                        # current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) + Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount.remaining=round(Decimal(current_commission_amount.remaining) + Decimal(employee_commission),2)
                        current_commission_amount.shift = shift
                        current_commission_amount.save()


                        # current_commission_archive_amount_value = current_commission_amount_archive.commission_amount
                        current_commission_amount_archive.commission_amount=round(Decimal(current_commission_amount_archive.commission_amount) + Decimal(employee_commission),2)
                        current_commission_amount_archive.remaining=round(Decimal(current_commission_amount_archive.remaining) + Decimal(employee_commission),2)
                        current_commission_amount_archive.shift = shift
                        current_commission_amount_archive.save()

                    else:
                        employee_commission = round(Decimal(order_total) * Decimal(branch_manager.fixed_commission) / 100,2)
                        commission = Commission()
                        commission.commission_amount = employee_commission
                        commission.paid_amount = 0
                        commission.remaining = employee_commission
                        commission.employee = branch_manager
                        commission.order = order
                        commission.branch = branch
                        commission.shift = shift
                        commission.save()

                        commission_archive = CommissionArchive()
                        commission_archive.commission_amount = employee_commission
                        commission_archive.paid_amount = 0
                        commission_archive.remaining = employee_commission
                        commission_archive.employee = branch_manager
                        commission_archive.order = order
                        commission_archive.branch = branch
                        commission_archive.shift = shift
                        commission_archive.commission = commission
                        commission_archive.save()


# -------------------------------------------------------------------calculate representative emp commission -----------------------------------------
        if representative_employee is not None:
            if representative_employee.deal_type == "only commission" or representative_employee.deal_type == "salary and commission":
                if representative_employee.commission_type == "fixed commission":
                    last_shift_date = Shift.objects.filter(branch=branch).last()
                    try:
                        # today = date.today()
                        current_commission_amount = Commission.objects.get(employee=representative_employee,date__range=(last_shift_date.start_at,datetime.now() ))
                    except Commission.DoesNotExist:
                        current_commission_amount = None

                    try:
                        # today = date.today()
                        current_commission_amount_archive = CommissionArchive.objects.get(employee=representative_employee,date__range=(last_shift_date.start_at,datetime.now() ))
                    except CommissionArchive.DoesNotExist:
                        current_commission_amount_archive = None

                    if(current_commission_amount):
                        employee_commission = round((Decimal(order.total_ex_vat)) * Decimal(representative_employee.fixed_commission) / 100,2)
                        # current_commission_amount_value = current_commission_amount.commission_amount
                        current_commission_amount.commission_amount=round(Decimal(current_commission_amount.commission_amount) + Decimal(employee_commission),2)
                        # current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) + Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount.remaining=round(Decimal(current_commission_amount.remaining) + Decimal(employee_commission),2)
                        current_commission_amount.shift = shift
                        current_commission_amount.save()


                        # current_commission_archive_amount_value = current_commission_amount_archive.commission_amount
                        current_commission_amount_archive.commission_amount=round(Decimal(current_commission_amount_archive.commission_amount) + Decimal(employee_commission),2)
                        current_commission_amount_archive.remaining=round(Decimal(current_commission_amount_archive.remaining) + Decimal(employee_commission),2)
                        current_commission_amount_archive.shift = shift
                        current_commission_amount_archive.save()

                    else:
                        employee_commission = round(Decimal(order_total) * Decimal(representative_employee.fixed_commission) / 100,2)
                        commission = Commission()
                        commission.commission_amount = employee_commission
                        commission.paid_amount = 0
                        commission.remaining = employee_commission
                        commission.employee = representative_employee
                        commission.order = order
                        commission.branch = branch
                        commission.shift = shift
                        commission.save()

                        commission_archive = CommissionArchive()
                        commission_archive.commission_amount = employee_commission
                        commission_archive.paid_amount = 0
                        commission_archive.remaining = employee_commission
                        commission_archive.employee = representative_employee
                        commission_archive.order = order
                        commission_archive.branch = branch
                        commission_archive.shift = shift
                        commission_archive.commission = commission
                        commission_archive.save()

        if products_final:
            for product_item in products_final:
                product = Product.objects.get(id=product_item['id'])
                sale_price = float(product_item['product_price'])
                price_after_discount = float(product_item['product_price']) - discount_per_item
                quantity = product_item['quantity']
                order.product.add(product,through_defaults={'quantity': quantity,'sale_price':sale_price,'product_name':product.name,'discount':discount_per_item,'price_after_discount':price_after_discount})
        if services_final:
            for service_item in services_final:
                service = Service.objects.get(id=service_item['id'])
                sale_price = float(service_item['service_price'])
                price_after_discount = float(service_item['service_price']) - discount_per_item
                quantity = service_item['quantity']
                order.service.add(service,through_defaults={'quantity': quantity,'sale_price':sale_price,'service_name':service.name,'discount':discount_per_item,'price_after_discount':price_after_discount,'employee':order.employee})
        # messages.success(request, _("order saved successfully"))


        # ---------------------------------------------------------
        # ZATCA B2C REPORTING (Simplified Invoice)
        # ---------------------------------------------------------
        report_simplified_invoice(request,order)
        # ---------------------------------------------------------
        # END ZATCA BLOCK
        # ---------------------------------------------------------


        messages.success(request,order.id)
        # return get_invoice(request,pk=order.id)


#-----------------------------------------------------------------------total income commission calculation--------------------------------------------------------------
        if order.employee.total_income_target is not None and order.employee.total_income_commission is not None:
            last_shift_date = Shift.objects.filter(branch=branch).last()
            emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).aggregate(sum=Sum('total_ex_vat')).get('sum')
            # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).aggregate(sum=Sum('tips')).get('sum')
            emp_total_income = Decimal(emp_total_income_orders)# + Decimal(emp_total_income_tips)

            target = order.employee.total_income_target
            last_shift_date = Shift.objects.filter(branch=branch).last()

            if Decimal(emp_total_income) > Decimal(target):
                extra_income = Decimal(emp_total_income) - Decimal(target)
                try:
                    current_commission_amount = Commission.objects.get(employee=order.employee,date__range=(last_shift_date.start_at,datetime.now() ))
                except Commission.DoesNotExist:
                    current_commission_amount = None

                try:
                    current_commission_amount_archive = CommissionArchive.objects.get(employee=order.employee,date__range=(last_shift_date.start_at,datetime.now() ))
                except CommissionArchive.DoesNotExist:
                    current_commission_amount_archive = None

                if(current_commission_amount):
                    employee_commission = round(Decimal(extra_income) * Decimal(order.employee.total_income_commission) / 100,2)
                    current_commission_amount.commission_amount= employee_commission
                    current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                    current_commission_amount.shift = shift
                    current_commission_amount.save()

                    current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                    current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                    current_commission_amount_archive.shift = shift
                    current_commission_amount_archive.save()

                else:
                    employee_commission = round(Decimal(extra_income) * Decimal(order.employee.total_income_commission) / 100,2)
                    commission = Commission()
                    commission.commission_amount = employee_commission
                    commission.paid_amount = 0
                    commission.remaining = employee_commission
                    commission.employee = order.employee
                    commission.branch = branch
                    commission.shift = shift
                    commission.save()

                    commission_archive = CommissionArchive()
                    commission_archive.commission_amount = employee_commission
                    commission_archive.paid_amount = 0
                    commission_archive.remaining = employee_commission
                    commission_archive.employee = order.employee
                    commission_archive.branch = branch
                    commission_archive.shift = shift
                    commission_archive.commission = commission
                    commission_archive.save()

#-----------------------------------------------------------------------total income commission calculation (branch manager) --------------------------------------------------------------
        if branch_manager:
            if branch_manager.total_income_target is not None and branch_manager.total_income_commission is not None:
                last_shift_date = Shift.objects.filter(branch=branch).last()
                emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).aggregate(sum=Sum('total_ex_vat')).get('sum')
                # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).aggregate(sum=Sum('tips')).get('sum')
                emp_total_income = Decimal(emp_total_income_orders)# + Decimal(emp_total_income_tips)

                target = branch_manager.total_income_target
                last_shift_date = Shift.objects.filter(branch=branch).last()

                if Decimal(emp_total_income) > Decimal(target):
                    extra_income = Decimal(emp_total_income) - Decimal(target)
                    try:
                        current_commission_amount = Commission.objects.get(employee=branch_manager,date__range=(last_shift_date.start_at,datetime.now() ))
                    except Commission.DoesNotExist:
                        current_commission_amount = None

                    try:
                        current_commission_amount_archive = CommissionArchive.objects.get(employee=branch_manager,date__range=(last_shift_date.start_at,datetime.now() ))
                    except CommissionArchive.DoesNotExist:
                        current_commission_amount_archive = None

                    if(current_commission_amount):
                        employee_commission = round(Decimal(extra_income) * Decimal(branch_manager.total_income_commission) / 100,2)
                        current_commission_amount.commission_amount= employee_commission
                        current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount.shift = shift
                        current_commission_amount.save()

                        current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                        current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount_archive.shift = shift
                        current_commission_amount_archive.save()

                    else:
                        employee_commission = round(Decimal(extra_income) * Decimal(branch_manager.total_income_commission) / 100,2)
                        commission = Commission()
                        commission.commission_amount = employee_commission
                        commission.paid_amount = 0
                        commission.remaining = employee_commission
                        commission.employee = branch_manager
                        commission.branch = branch
                        commission.shift = shift
                        commission.save()

                        commission_archive = CommissionArchive()
                        commission_archive.commission_amount = employee_commission
                        commission_archive.paid_amount = 0
                        commission_archive.remaining = employee_commission
                        commission_archive.employee = branch_manager
                        commission_archive.branch = branch
                        commission_archive.shift = shift
                        commission_archive.commission = commission
                        commission_archive.save()


#-----------------------------------------------------------------------total income commission calculation (representative emp) --------------------------------------------------------------
        if representative_employee is not None:
            if order.representative_employee.total_income_target is not None and order.employee.total_income_commission is not None:
                last_shift_date = Shift.objects.filter(branch=branch).last()
                emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(representative_employee=order.representative_employee).aggregate(sum=Sum('total_ex_vat')).get('sum')
                # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).aggregate(sum=Sum('tips')).get('sum')
                emp_total_income = Decimal(emp_total_income_orders)# + Decimal(emp_total_income_tips)

                target = order.representative_employee.total_income_target
                last_shift_date = Shift.objects.filter(branch=branch).last()

                if Decimal(emp_total_income) > Decimal(target):
                    extra_income = Decimal(emp_total_income) - Decimal(target)
                    try:
                        current_commission_amount = Commission.objects.get(employee=order.representative_employee,date__range=(last_shift_date.start_at,datetime.now() ))
                    except Commission.DoesNotExist:
                        current_commission_amount = None

                    try:
                        current_commission_amount_archive = CommissionArchive.objects.get(employee=order.representative_employee,date__range=(last_shift_date.start_at,datetime.now() ))
                    except CommissionArchive.DoesNotExist:
                        current_commission_amount_archive = None

                    if(current_commission_amount):
                        employee_commission = round(Decimal(extra_income) * Decimal(order.representative_employee.total_income_commission) / 100,2)
                        current_commission_amount.commission_amount= employee_commission
                        current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount.shift = shift
                        current_commission_amount.save()

                        current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                        current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount_archive.shift = shift
                        current_commission_amount_archive.save()

                    else:
                        employee_commission = round(Decimal(extra_income) * Decimal(order.representative_employee.total_income_commission) / 100,2)
                        commission = Commission()
                        commission.commission_amount = employee_commission
                        commission.paid_amount = 0
                        commission.remaining = employee_commission
                        commission.employee = order.representative_employee
                        commission.branch = branch
                        commission.shift = shift
                        commission.save()

                        commission_archive = CommissionArchive()
                        commission_archive.commission_amount = employee_commission
                        commission_archive.paid_amount = 0
                        commission_archive.remaining = employee_commission
                        commission_archive.employee = order.representative_employee
                        commission_archive.branch = branch
                        commission_archive.shift = shift
                        commission_archive.commission = commission
                        commission_archive.save()
        # invoice = create_and_report_invoice(order)
        return redirect("orders")
    # Checking if the order is created from bookings
    booking = None
    if(from_booking):
        try:
            booking = Bookings.objects.get(id=from_booking)
            booking_customer_id = booking.customer.id
        except Bookings.DoesNotExist:
            booking = None
            booking_customer_id = None
    else:
        booking_customer_id = None
    # user_branches = Branch.objects.filter(customuser=request.user)
    products = Product.objects.filter(branch=request.session['branch_id'])
    services = Service.objects.filter(branch=request.session['branch_id'])
    customers = Customer.objects.filter(branch=request.session['branch_id'])
    employees = Employee.objects.filter(branch=request.session['branch_id']).filter(status="active").exclude(position = "branch manager").exclude(position = "representative")
    representative_employees = Employee.objects.filter(branch=request.session['branch_id']).filter(status="active").filter(position = "representative")
    salon = CustomUser.objects.get(id=request.user.id).user_salon
    customer_form = CustomerForm(user=request.user)
    context = {
        'products':products,
        'services':services,
        'customers':customers,
        'employees':employees,
        'representative_employees':representative_employees,
        'salon':salon,
        'customer_form':customer_form,
        'booking':booking,
        'booking_customer_id':booking_customer_id,
    }
    return render(request, 'orders/create.html', context)

####################################################### order can not be updated ##############################################
# @login_required(login_url='/members/login_user')
# def update_order(request, pk):
#         order = Order.objects.get(id=pk)
#         context={
#             'order':order
#         }
#         return render(request, 'orders/update.html', context)


def report_simplified_invoice(request, order, invoice_type_code='388', instruction_note=''):
    """
    Report invoice to ZATCA

    Args:
        invoice_type_code: '388' (invoice), '381' (credit note), '383' (debit note)
        instruction_note: Reason for credit/debit note
    """
    # 1️⃣ Load latest active ZATCA config
    branch = Branch.objects.get(id=request.session['branch_id'])
    config = (
        ZatcaConfig.objects
        .filter(is_active=True)
        .order_by('-id')
        .first()
    )

    if not config or not config.production_csid or branch.salon.tax_status == False:
        print("⚠️ ZATCA onboarding not completed — skipping reporting.")
        return
    else:
        last_invoice = Invoice.objects.order_by('-id').first()
        if last_invoice is None:
            icv = 1
            pih = base64.b64encode(
                hashlib.sha256(b"0").digest()
            ).decode()
        else:
            icv = last_invoice.icv + 1
            pih = last_invoice.invoice_hash

        # 2️⃣ Create Invoice model
        invoice = Invoice.objects.create(
            order=order,
            uuid=str(uuid.uuid4()).upper(),
            invoice_number=order.invoice_no,
            total_excluding_vat=order.total_ex_vat,
            total_vat=order.vat_amount,
            icv=icv,
            pih=pih,
            total_including_vat=order.total,
            currency="SAR",
            xml_string="",
        )

        # 3️⃣ Load invoice XML template
        invoicing_app = apps.get_app_config('invoicing')
        xml_template_path = os.path.join(invoicing_app.path, 'inv_template', 'invoice.xml')

        parser = etree.XMLParser(remove_blank_text=False)
        base_document = etree.parse(xml_template_path, parser)

        # 4️⃣ Modify XML with dynamic type code
        updated_xml = invoice_helper.modify_xml(
            base_document,
            invoice_id=invoice.invoice_number,
            invoice_type_codename="0200000",   # simplified
            invoice_type_code_value=invoice_type_code,  # 388/381/383
            icv=invoice.icv,
            pih=invoice.pih,
            instruction_note=instruction_note,  # Credit/Debit note reason
            order=order,
            branch=branch
        )

        # 5️⃣ Prepare certificate + private key
        private_key = config.private_key_pem
        x509_certificate_content = base64.b64decode(config.csid).decode("utf-8")

        # 6️⃣ Sign invoice
        signed_payload = einvoice_signer.get_request_api(
            updated_xml,
            x509_certificate_content,
            private_key
        )

        # 7️⃣ Report to ZATCA
        response = api_helper.invoice_reporting(config, signed_payload)
        response_json = json.loads(response)
        print(response_json)

        # 8️⃣ Extract invoiceHash + QR
        signed_payload_dict = json.loads(signed_payload)
        invoice_hash = signed_payload_dict["invoiceHash"]

        invoice_hash_extracted, qr_code = invoice_helper.extract_invoice_hash_and_base64_qr_code(
            signed_payload_dict["invoice"]
        )

        if invoice_hash_extracted is not None:
            # 9️⃣ Save signed XML + QR + ZATCA response
            invoice.xml_string = signed_payload_dict["invoice"]
            invoice.qr_data = qr_code
            invoice.invoice_hash = invoice_hash_extracted
            invoice.zatca_request_id = response_json.get("requestID")
            invoice.zatca_response_body = response
            invoice.zatca_status = (
                Invoice.ZatcaStatus.REPORTED
                if response_json.get("reportingStatus") == "REPORTED"
                else Invoice.ZatcaStatus.FAILED
            )
            invoice.save()

            # Log the type
            note_type = {
                '388': 'Standard Invoice',
                '381': 'Credit Note',
                '383': 'Debit Note'
            }.get(invoice_type_code, 'Unknown')
            print(f"✅ ZATCA {note_type} reported successfully.")
        else:
            return

# views.py

@login_required
def create_credit_note(request, order_id):
    branch = Branch.objects.get(id=request.session['branch_id'])
    config = (
        ZatcaConfig.objects
        .filter(is_active=True)
        .order_by('-id')
        .first()
    )

    if not config or not config.production_csid:
        print("⚠️ ZATCA onboarding not completed — skipping reporting.")
        messages.success(request, _("You are not allowed to create credit note since you are not connected to ZATCA"))
        return redirect('orders')
    """Create credit note for an existing order"""
    original_order = get_object_or_404(Order, id=order_id)
    branch = Branch.objects.get(id=request.session['branch_id'])

    # Check permission
    deny = check_branch_access(request, original_order)
    if deny:
        return deny

    if request.method == "POST":
        reason = request.POST.get('credit_note_reason', '').strip()

        if not reason:
            messages.error(request, _("Credit note reason is required"))
            return redirect('orders')

        # 1. Call delete_order logic to reverse commissions
        # (We'll extract this into a helper function)
        reverse_order_commissions(original_order, branch)

        # 2. Update original order status
        original_order.status = "deleted_for_credit_note"
        original_order.credit_note_reason = reason
        original_order.save()

        # 3. Create credit note order record (negative amounts)
        credit_note_order = Order.objects.create(
            employee=original_order.employee,
            representative_employee=original_order.representative_employee,
            customer=original_order.customer,
            total=original_order.total,  # Negative
            total_ex_vat=original_order.total_ex_vat,
            vat_amount=original_order.vat_amount if original_order.vat_amount else 0,
            discount=0,
            payment_method=original_order.payment_method,
            user=request.user,
            branch=branch,
            shift=Shift.objects.filter(branch=branch).last(),
            invoice_type='381',
            related_invoice=original_order,
            credit_note_reason=reason,
            employee_commission=0,
            branch_manager_commission=0,
            representative_commission=0,
            profit=0
        )

        for order_product in original_order.orderproduct_set.all():
            credit_note_order.product.add(
                order_product.product,
                through_defaults={
                    'quantity': order_product.quantity,
                    'sale_price': order_product.sale_price,
                    'product_name': order_product.product_name,
                    'discount': 0,
                    'price_after_discount': order_product.price_after_discount
                }
            )

        for order_service in original_order.orderservice_set.all():
            credit_note_order.service.add(
                order_service.service,
                through_defaults={
                    'quantity': order_service.quantity,
                    'sale_price': order_service.sale_price,
                    'service_name': order_service.service_name,
                    'discount': 0,
                    'price_after_discount': order_service.price_after_discount,
                    'employee': original_order.employee
                }
            )

        # 4. Report credit note to ZATCA
        report_simplified_invoice(
            request,
            credit_note_order,
            invoice_type_code='381',
            instruction_note=reason
        )

        messages.success(request, _("Credit note created successfully"))
        return redirect('orders')

    # GET request - show confirmation form
    context = {
        'order': original_order
    }
    return render(request, 'orders/create_credit_note.html', context)

@login_required
def create_debit_note(request, order_id):
    branch = Branch.objects.get(id=request.session['branch_id'])
    config = (
        ZatcaConfig.objects
        .filter(is_active=True)
        .order_by('-id')
        .first()
    )

    if not config or not config.production_csid:
        print("⚠️ ZATCA onboarding not completed — skipping reporting.")
        messages.success(request, _("You are not allowed to create debit note since you are not connected to ZATCA"))
        return redirect('orders')
    """Create debit note for an existing order"""
    original_order = get_object_or_404(Order, id=order_id)
    branch = Branch.objects.get(id=request.session['branch_id'])

    # Check permission
    deny = check_branch_access(request, original_order)
    if deny:
        return deny

    if request.method == "POST":
        # Parse new/updated services and products
        products_final = []
        services_final = []

        products = request.POST.getlist('products-list[]')
        if products:
            products_str = json.dumps(products).replace("\"{", "{").replace("}\"", "}").replace("\\", "")
            products_final = json.loads(products_str)

        services = request.POST.getlist('services-list[]')
        if services:
            services_str = json.dumps(services).replace("\"{", "{").replace("}\"", "}").replace("\\", "")
            services_final = json.loads(services_str)

        # Calculate differences (delta)
        delta_services = []
        delta_products = []
        delta_total = Decimal('0.00')

        # Check for service additions/increases
        for service_item in services_final:
            original_service = original_order.orderservice_set.filter(
                service_id=service_item['id']
            ).first()

            new_price = Decimal(str(service_item['service_price']))
            new_qty = int(service_item['quantity'])

            if original_service:
                # Service exists - check for price/quantity increase
                original_total = Decimal(str(original_service.sale_price)) * original_service.quantity
                new_total = new_price * new_qty

                if new_total > original_total:
                    delta = new_total - original_total
                    delta_services.append({
                        'service_id': service_item['id'],
                        'delta_amount': delta,
                        'quantity_diff': new_qty - original_service.quantity,
                        'price': new_price
                    })
                    delta_total += delta
            else:
                # New service added
                delta = new_price * new_qty
                delta_services.append({
                    'service_id': service_item['id'],
                    'delta_amount': delta,
                    'quantity_diff': new_qty,
                    'price': new_price
                })
                delta_total += delta

        # Similar logic for products
        for product_item in products_final:
            original_product = original_order.orderproduct_set.filter(
                product_id=product_item['id']
            ).first()

            new_price = Decimal(str(product_item['product_price']))
            new_qty = int(product_item['quantity'])

            if original_product:
                original_total = Decimal(str(original_product.sale_price)) * original_product.quantity
                new_total = new_price * new_qty

                if new_total > original_total:
                    delta = new_total - original_total
                    delta_products.append({
                        'product_id': product_item['id'],
                        'delta_amount': delta,
                        'quantity_diff': new_qty - original_product.quantity,
                        'price': new_price
                    })
                    delta_total += delta
            else:
                delta = new_price * new_qty
                delta_products.append({
                    'product_id': product_item['id'],
                    'delta_amount': delta,
                    'quantity_diff': new_qty,
                    'price': new_price
                })
                delta_total += delta

        # If no changes, don't save
        if delta_total <= 0:
            messages.warning(request, _("No increases detected. Debit note not created."))
            return redirect('orders')

        # Calculate VAT on delta
        if request.POST.get('vat'):
            delta_vat = Decimal(request.POST.get('vat'))
        else:
            delta_vat = delta_total * Decimal('0.15')

        delta_total_with_vat = delta_total + delta_vat

        # Create debit note order
        debit_note_order = Order.objects.create(
            employee=original_order.employee,
            representative_employee=original_order.representative_employee,
            customer=original_order.customer,
            total=delta_total_with_vat,
            total_ex_vat=delta_total,
            vat_amount=delta_vat,
            discount=0,
            payment_method=request.POST.get('payment_method', original_order.payment_method),
            user=request.user,
            branch=branch,
            shift=Shift.objects.filter(branch=branch).last(),
            invoice_type='383',
            related_invoice=original_order,
            employee_commission=0,
            branch_manager_commission=0,
            representative_commission=0,
            profit=delta_total  # Simplified
        )

        # Add only delta items to debit note
        for delta_service in delta_services:
            service = Service.objects.get(id=delta_service['service_id'])
            debit_note_order.service.add(
                service,
                through_defaults={
                    'quantity': delta_service['quantity_diff'],
                    'sale_price': delta_service['price'],
                    'service_name': service.name,
                    'discount': 0,
                    'price_after_discount': delta_service['delta_amount'] / delta_service['quantity_diff'] if delta_service['quantity_diff'] > 0 else delta_service['delta_amount'],
                    'employee': original_order.employee
                }
            )

        for delta_product in delta_products:
            product = Product.objects.get(id=delta_product['product_id'])
            debit_note_order.product.add(
                product,
                through_defaults={
                    'quantity': delta_product['quantity_diff'],
                    'sale_price': delta_product['price'],
                    'product_name': product.name,
                    'discount': 0,
                    'price_after_discount': delta_product['delta_amount'] / delta_product['quantity_diff'] if delta_product['quantity_diff'] > 0 else delta_product['delta_amount']
                }
            )

        # Update original order's products/services
        # (This updates the original order with new totals)
        # Add commission calculations if needed...

        # Report debit note to ZATCA
        report_simplified_invoice(
            request,
            debit_note_order,
            invoice_type_code='383',
            instruction_note=f"Additional charges to invoice {original_order.invoice_no}"
        )

        messages.success(request, _("Debit note created successfully"))
        return redirect('orders')

    # GET request - render form with pre-filled data
    products = Product.objects.filter(branch=branch)
    services = Service.objects.filter(branch=branch)
    customers = Customer.objects.filter(branch=branch)
    employees = Employee.objects.filter(branch=branch).filter(status="active").exclude(position="branch manager").exclude(position="representative")
    representative_employees = Employee.objects.filter(branch=branch).filter(status="active").filter(position="representative")

    context = {
        'products': products,
        'services': services,
        'customers': customers,
        'employees': employees,
        'representative_employees': representative_employees,
        'original_order': original_order,
        'is_debit_note': True,
    }
    return render(request, 'orders/create_debit_note.html', context)


def reverse_order_commissions(order, branch):
    """
    Helper function to reverse commissions (extracted from delete_order)
    """
    branch_manager = Employee.objects.filter(branch=branch).filter(position="branch manager").first()

    # Reverse cashier cash
    if order.payment_method == 'cash':
        order.user.cashier_cash = Decimal(order.user.cashier_cash) - Decimal(order.total)
        if order.tips_payment_method == 'cash' and order.tips:
            order.user.cashier_cash = Decimal(order.user.cashier_cash) + Decimal(order.tips)
        order.user.save()

    # Reverse employee commission
    if order.employee.fixed_commission is not None and order.employee_commission:
        commission = Commission.objects.filter(employee=order.employee).last()
        commission_archive = CommissionArchive.objects.filter(employee=order.employee).last()

        if commission is not None:
            commission.commission_amount = Decimal(commission.commission_amount) - Decimal(order.employee_commission)
            commission.remaining = Decimal(commission.remaining) - Decimal(order.employee_commission)
            commission.save()

        if commission_archive is not None:
            commission_archive.commission_amount = Decimal(commission_archive.commission_amount) - Decimal(order.employee_commission)
            commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(order.employee_commission)
            commission_archive.save()

    # Reverse branch manager commission
    if branch_manager and branch_manager.fixed_commission is not None and order.branch_manager_commission:
        commission = Commission.objects.filter(employee=branch_manager).last()
        commission_archive = CommissionArchive.objects.filter(employee=branch_manager).last()

        if commission is not None:
            commission.commission_amount = Decimal(commission.commission_amount) - Decimal(order.branch_manager_commission)
            commission.remaining = Decimal(commission.remaining) - Decimal(order.branch_manager_commission)
            commission.save()

        if commission_archive is not None:
            commission_archive.commission_amount = Decimal(commission_archive.commission_amount) - Decimal(order.branch_manager_commission)
            commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(order.branch_manager_commission)
            commission_archive.save()

    # Reverse representative employee commission
    if order.representative_employee and order.representative_employee.fixed_commission is not None and order.representative_commission:
        commission = Commission.objects.filter(employee=order.representative_employee).last()
        commission_archive = CommissionArchive.objects.filter(employee=order.representative_employee).last()

        if commission is not None:
            commission.commission_amount = Decimal(commission.commission_amount) - Decimal(order.representative_commission)
            commission.remaining = Decimal(commission.remaining) - Decimal(order.representative_commission)
            commission.save()

        if commission_archive is not None:
            commission_archive.commission_amount = Decimal(commission_archive.commission_amount) - Decimal(order.representative_commission)
            commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(order.representative_commission)
            commission_archive.save()

# ---------------------------------------------------------- target commission update ------------------------------------------------------------------
    if order.employee.total_income_commission is not None:
        last_shift = Shift.objects.filter(branch=branch).filter(end_at=None).last()
        if last_shift is not None:
            if order.employee.total_income_target is not None and order.employee.total_income_commission is not None:
                last_shift_date = Shift.objects.filter(branch=branch).last()
                emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('total_ex_vat')).get('sum')
                if emp_total_income_orders is None:
                    emp_total_income_orders = 0
                # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('tips')).get('sum')
                # if emp_total_income_tips is None:
                #     emp_total_income_tips = 0
                emp_total_income = Decimal(emp_total_income_orders) #+ Decimal(emp_total_income_tips)

                target = order.employee.total_income_target
                last_shift_date = Shift.objects.filter(branch=branch).last()

                if Decimal(emp_total_income) > Decimal(target):
                    extra_income = Decimal(emp_total_income) - Decimal(target)
                    try:
                        current_commission_amount = Commission.objects.filter(employee=order.employee).filter(shift=last_shift).first()
                    except Commission.DoesNotExist:
                        current_commission_amount = None

                    try:
                        current_commission_amount_archive = CommissionArchive.objects.filter(employee=order.employee).filter(shift=last_shift).first()
                    except CommissionArchive.DoesNotExist:
                        current_commission_amount_archive = None

                    if(current_commission_amount):
                        employee_commission = round(Decimal(extra_income) * Decimal(order.employee.total_income_commission) / 100,2)
                        current_commission_amount.commission_amount= employee_commission
                        current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount.shift = last_shift
                        current_commission_amount.save()

                        current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                        current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                        current_commission_amount_archive.shift = last_shift
                        current_commission_amount_archive.save()

                    else:
                        # there is work here to recalculate orders
                        employee_commission = round(Decimal(extra_income) * Decimal(order.employee.total_income_commission) / 100,2)
                        commission = Commission()
                        commission.commission_amount = employee_commission
                        commission.paid_amount = 0
                        commission.remaining = employee_commission
                        commission.employee = order.employee
                        commission.branch = branch
                        commission.shift = last_shift
                        commission.save()

                        commission_archive = CommissionArchive()
                        commission_archive.commission_amount = employee_commission
                        commission_archive.paid_amount = 0
                        commission_archive.remaining = employee_commission
                        commission_archive.employee = order.employee
                        commission_archive.branch = branch
                        commission_archive.shift = last_shift
                        commission_archive.commission = commission
                        commission_archive.save()
                else:
                    emp_target_record = Commission.objects.filter(branch=branch).filter(employee=order.employee).filter(shift=last_shift).last()
                    if emp_target_record is not None:
                        emp_target_record.delete()
                        emp_target_record_archive = CommissionArchive.objects.filter(branch=branch).filter(shift=last_shift).filter(employee=order.employee).filter(commission=emp_target_record).last()
                        emp_target_record_archive.delete()
# ---------------------------------------------------------- target commission update (branch manager) ------------------------------------------------------------------
    if branch_manager:
        if branch_manager.total_income_commission is not None:
            last_shift = Shift.objects.filter(branch=branch).filter(end_at=None).last()
            if last_shift is not None:
                if branch_manager.total_income_target is not None and branch_manager.total_income_commission is not None:
                    last_shift_date = Shift.objects.filter(branch=branch).last()
                    emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=branch_manager).exclude(id=order.id).aggregate(sum=Sum('total_ex_vat')).get('sum',0)
                    if emp_total_income_orders is None:
                        emp_total_income_orders = 0
                    # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('tips')).get('sum')
                    # if emp_total_income_tips is None:
                    #     emp_total_income_tips = 0
                    emp_total_income = Decimal(emp_total_income_orders) #+ Decimal(emp_total_income_tips)

                    target = branch_manager.total_income_target
                    last_shift_date = Shift.objects.filter(branch=branch).last()

                    if Decimal(emp_total_income) > Decimal(target):
                        extra_income = Decimal(emp_total_income) - Decimal(target)
                        try:
                            current_commission_amount = Commission.objects.filter(employee=branch_manager).filter(shift=last_shift).first()
                        except Commission.DoesNotExist:
                            current_commission_amount = None

                        try:
                            current_commission_amount_archive = CommissionArchive.objects.filter(employee=branch_manager).filter(shift=last_shift).first()
                        except CommissionArchive.DoesNotExist:
                            current_commission_amount_archive = None

                        if(current_commission_amount):
                            employee_commission = round(Decimal(extra_income) * Decimal(branch_manager.total_income_commission) / 100,2)
                            current_commission_amount.commission_amount= employee_commission
                            current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                            current_commission_amount.shift = last_shift
                            current_commission_amount.save()

                            current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                            current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                            current_commission_amount_archive.shift = last_shift
                            current_commission_amount_archive.save()

                        else:
                            # there is work here to recalculate orders
                            employee_commission = round(Decimal(extra_income) * Decimal(branch_manager.total_income_commission) / 100,2)
                            commission = Commission()
                            commission.commission_amount = employee_commission
                            commission.paid_amount = 0
                            commission.remaining = employee_commission
                            commission.employee = branch_manager
                            commission.branch = branch
                            commission.shift = last_shift
                            commission.save()

                            commission_archive = CommissionArchive()
                            commission_archive.commission_amount = employee_commission
                            commission_archive.paid_amount = 0
                            commission_archive.remaining = employee_commission
                            commission_archive.employee = branch_manager
                            commission_archive.branch = branch
                            commission_archive.shift = last_shift
                            commission_archive.commission = commission
                            commission_archive.save()
                    else:
                        emp_target_record = Commission.objects.filter(branch=branch).filter(employee=branch_manager).filter(shift=last_shift).last()
                        if emp_target_record is not None:
                            emp_target_record.delete()
                            emp_target_record_archive = CommissionArchive.objects.filter(branch=branch).filter(shift=last_shift).filter(employee=branch_manager).filter(commission=emp_target_record).last()
                            emp_target_record_archive.delete()


# ---------------------------------------------------------- target commission update (representative emp) ------------------------------------------------------------------
    if order.representative_employee is not None:
        if order.representative_employee.total_income_commission is not None:
            last_shift = Shift.objects.filter(branch=branch).filter(end_at=None).last()
            if last_shift is not None:
                if order.representative_employee.total_income_target is not None and order.representative_employee.total_income_commission is not None:
                    last_shift_date = Shift.objects.filter(branch=branch).last()
                    emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.representative_employee).exclude(id=order.id).aggregate(sum=Sum('total_ex_vat')).get('sum')
                    if emp_total_income_orders is None:
                        emp_total_income_orders = 0
                    # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('tips')).get('sum')
                    # if emp_total_income_tips is None:
                    #     emp_total_income_tips = 0
                    emp_total_income = Decimal(emp_total_income_orders) #+ Decimal(emp_total_income_tips)

                    target = order.representative_employee.total_income_target
                    last_shift_date = Shift.objects.filter(branch=branch).last()

                    if Decimal(emp_total_income) > Decimal(target):
                        extra_income = Decimal(emp_total_income) - Decimal(target)
                        try:
                            current_commission_amount = Commission.objects.filter(employee=order.representative_employee).filter(shift=last_shift).first()
                        except Commission.DoesNotExist:
                            current_commission_amount = None

                        try:
                            current_commission_amount_archive = CommissionArchive.objects.filter(employee=order.representative_employee).filter(shift=last_shift).first()
                        except CommissionArchive.DoesNotExist:
                            current_commission_amount_archive = None

                        if(current_commission_amount):
                            employee_commission = round(Decimal(extra_income) * Decimal(order.representative_employee.total_income_commission) / 100,2)
                            current_commission_amount.commission_amount= employee_commission
                            current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                            current_commission_amount.shift = last_shift
                            current_commission_amount.save()

                            current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                            current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                            current_commission_amount_archive.shift = last_shift
                            current_commission_amount_archive.save()

                        else:
                            # there is work here to recalculate orders
                            employee_commission = round(Decimal(extra_income) * Decimal(order.representative_employee.total_income_commission) / 100,2)
                            commission = Commission()
                            commission.commission_amount = employee_commission
                            commission.paid_amount = 0
                            commission.remaining = employee_commission
                            commission.employee = order.representative_employee
                            commission.branch = branch
                            commission.shift = last_shift
                            commission.save()

                            commission_archive = CommissionArchive()
                            commission_archive.commission_amount = employee_commission
                            commission_archive.paid_amount = 0
                            commission_archive.remaining = employee_commission
                            commission_archive.employee = order.representative_employee
                            commission_archive.branch = branch
                            commission_archive.shift = last_shift
                            commission_archive.commission = commission
                            commission_archive.save()
                    else:
                        emp_target_record = Commission.objects.filter(branch=branch).filter(employee=order.representative_employee).filter(shift=last_shift).last()
                        if emp_target_record is not None:
                            emp_target_record.delete()
                            emp_target_record_archive = CommissionArchive.objects.filter(branch=branch).filter(shift=last_shift).filter(employee=order.representative_employee).filter(commission=emp_target_record).last()
                            emp_target_record_archive.delete()



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='sales_invoices')
@transaction.atomic
def delete_order(request, pk):
    user_branch = Branch.objects.filter(id=request.session['branch_id'])
    branch = Branch.objects.get(id=request.session['branch_id'])
    branch_manager = Employee.objects.filter(branch=branch).filter(position="branch manager").first()
    order = Order.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, order)
    if deny: return deny
    if request.method == "POST":
        if order.payment_method == 'cash':
            order.user.cashier_cash = Decimal(order.user.cashier_cash) - Decimal(order.total)
            if order.tips_payment_method == 'cash':
                order.user.cashier_cash = Decimal(order.user.cashier_cash) + Decimal(order.tips)
            order.user.save()
# order employee commission
        if order.employee.fixed_commission is not None:
            commission = Commission.objects.filter(employee = order.employee).last()
            commission_archive = CommissionArchive.objects.filter(employee = order.employee).last()
            if commission is not None:
                commission.commission_amount = Decimal(commission.commission_amount) - Decimal(order.employee_commission)
                commission.remaining = Decimal(commission.remaining) - Decimal(order.employee_commission)
                commission.save()

            if commission_archive is not None:
                commission_archive.commission_amount = Decimal(commission_archive.commission_amount) - Decimal(order.employee_commission)
                commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(order.employee_commission)
                commission_archive.save()
# branch manager commission
        if branch_manager:
            if branch_manager.fixed_commission is not None:
                commission = Commission.objects.filter(employee = branch_manager).last()
                commission_archive = CommissionArchive.objects.filter(employee = branch_manager).last()
                if commission is not None:
                    commission.commission_amount = Decimal(commission.commission_amount) - Decimal(order.branch_manager_commission)
                    commission.remaining = Decimal(commission.remaining) - Decimal(order.branch_manager_commission)
                    commission.save()

                if commission_archive is not None:
                    commission_archive.commission_amount = Decimal(commission_archive.commission_amount) - Decimal(order.branch_manager_commission)
                    commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(order.branch_manager_commission)
                    commission_archive.save()

# representative employee commission
        if order.representative_employee is not None:
            if order.representative_employee.fixed_commission is not None:
                commission = Commission.objects.filter(employee = order.representative_employee).last()
                commission_archive = CommissionArchive.objects.filter(employee = order.representative_employee).last()
                if commission is not None:
                    commission.commission_amount = Decimal(commission.commission_amount) - Decimal(order.representative_commission)
                    commission.remaining = Decimal(commission.remaining) - Decimal(order.representative_commission)
                    commission.save()

                if commission_archive is not None:
                    commission_archive.commission_amount = Decimal(commission_archive.commission_amount) - Decimal(order.representative_commission)
                    commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(order.representative_commission)
                    commission_archive.save()
# ---------------------------------------------------------- target commission update ------------------------------------------------------------------
        if order.employee.total_income_commission is not None:
            last_shift = Shift.objects.filter(branch=branch).filter(end_at=None).last()
            if last_shift is not None:
                if order.employee.total_income_target is not None and order.employee.total_income_commission is not None:
                    last_shift_date = Shift.objects.filter(branch=branch).last()
                    emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('total_ex_vat')).get('sum')
                    if emp_total_income_orders is None:
                        emp_total_income_orders = 0
                    # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('tips')).get('sum')
                    # if emp_total_income_tips is None:
                    #     emp_total_income_tips = 0
                    emp_total_income = Decimal(emp_total_income_orders) #+ Decimal(emp_total_income_tips)

                    target = order.employee.total_income_target
                    last_shift_date = Shift.objects.filter(branch=branch).last()

                    if Decimal(emp_total_income) > Decimal(target):
                        extra_income = Decimal(emp_total_income) - Decimal(target)
                        try:
                            current_commission_amount = Commission.objects.filter(employee=order.employee).filter(shift=last_shift).first()
                        except Commission.DoesNotExist:
                            current_commission_amount = None

                        try:
                            current_commission_amount_archive = CommissionArchive.objects.filter(employee=order.employee).filter(shift=last_shift).first()
                        except CommissionArchive.DoesNotExist:
                            current_commission_amount_archive = None

                        if(current_commission_amount):
                            employee_commission = round(Decimal(extra_income) * Decimal(order.employee.total_income_commission) / 100,2)
                            current_commission_amount.commission_amount= employee_commission
                            current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                            current_commission_amount.shift = last_shift
                            current_commission_amount.save()

                            current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                            current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                            current_commission_amount_archive.shift = last_shift
                            current_commission_amount_archive.save()

                        else:
                            # there is work here to recalculate orders
                            employee_commission = round(Decimal(extra_income) * Decimal(order.employee.total_income_commission) / 100,2)
                            commission = Commission()
                            commission.commission_amount = employee_commission
                            commission.paid_amount = 0
                            commission.remaining = employee_commission
                            commission.employee = order.employee
                            commission.branch = branch
                            commission.shift = last_shift
                            commission.save()

                            commission_archive = CommissionArchive()
                            commission_archive.commission_amount = employee_commission
                            commission_archive.paid_amount = 0
                            commission_archive.remaining = employee_commission
                            commission_archive.employee = order.employee
                            commission_archive.branch = branch
                            commission_archive.shift = last_shift
                            commission_archive.commission = commission
                            commission_archive.save()
                    else:
                        emp_target_record = Commission.objects.filter(branch=branch).filter(employee=order.employee).filter(shift=last_shift).last()
                        if emp_target_record is not None:
                            emp_target_record.delete()
                            emp_target_record_archive = CommissionArchive.objects.filter(branch=branch).filter(shift=last_shift).filter(employee=order.employee).filter(commission=emp_target_record).last()
                            emp_target_record_archive.delete()
# ---------------------------------------------------------- target commission update (branch manager) ------------------------------------------------------------------
        if branch_manager:
            if branch_manager.total_income_commission is not None:
                last_shift = Shift.objects.filter(branch=branch).filter(end_at=None).last()
                if last_shift is not None:
                    if branch_manager.total_income_target is not None and branch_manager.total_income_commission is not None:
                        last_shift_date = Shift.objects.filter(branch=branch).last()
                        emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=branch_manager).exclude(id=order.id).aggregate(sum=Sum('total_ex_vat')).get('sum',0)
                        if emp_total_income_orders is None:
                            emp_total_income_orders = 0
                        # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('tips')).get('sum')
                        # if emp_total_income_tips is None:
                        #     emp_total_income_tips = 0
                        emp_total_income = Decimal(emp_total_income_orders) #+ Decimal(emp_total_income_tips)

                        target = branch_manager.total_income_target
                        last_shift_date = Shift.objects.filter(branch=branch).last()

                        if Decimal(emp_total_income) > Decimal(target):
                            extra_income = Decimal(emp_total_income) - Decimal(target)
                            try:
                                current_commission_amount = Commission.objects.filter(employee=branch_manager).filter(shift=last_shift).first()
                            except Commission.DoesNotExist:
                                current_commission_amount = None

                            try:
                                current_commission_amount_archive = CommissionArchive.objects.filter(employee=branch_manager).filter(shift=last_shift).first()
                            except CommissionArchive.DoesNotExist:
                                current_commission_amount_archive = None

                            if(current_commission_amount):
                                employee_commission = round(Decimal(extra_income) * Decimal(branch_manager.total_income_commission) / 100,2)
                                current_commission_amount.commission_amount= employee_commission
                                current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                                current_commission_amount.shift = last_shift
                                current_commission_amount.save()

                                current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                                current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                                current_commission_amount_archive.shift = last_shift
                                current_commission_amount_archive.save()

                            else:
                                # there is work here to recalculate orders
                                employee_commission = round(Decimal(extra_income) * Decimal(branch_manager.total_income_commission) / 100,2)
                                commission = Commission()
                                commission.commission_amount = employee_commission
                                commission.paid_amount = 0
                                commission.remaining = employee_commission
                                commission.employee = branch_manager
                                commission.branch = branch
                                commission.shift = last_shift
                                commission.save()

                                commission_archive = CommissionArchive()
                                commission_archive.commission_amount = employee_commission
                                commission_archive.paid_amount = 0
                                commission_archive.remaining = employee_commission
                                commission_archive.employee = branch_manager
                                commission_archive.branch = branch
                                commission_archive.shift = last_shift
                                commission_archive.commission = commission
                                commission_archive.save()
                        else:
                            emp_target_record = Commission.objects.filter(branch=branch).filter(employee=branch_manager).filter(shift=last_shift).last()
                            if emp_target_record is not None:
                                emp_target_record.delete()
                                emp_target_record_archive = CommissionArchive.objects.filter(branch=branch).filter(shift=last_shift).filter(employee=branch_manager).filter(commission=emp_target_record).last()
                                emp_target_record_archive.delete()


# ---------------------------------------------------------- target commission update (representative emp) ------------------------------------------------------------------
        if order.representative_employee is not None:
            if order.representative_employee.total_income_commission is not None:
                last_shift = Shift.objects.filter(branch=branch).filter(end_at=None).last()
                if last_shift is not None:
                    if order.representative_employee.total_income_target is not None and order.representative_employee.total_income_commission is not None:
                        last_shift_date = Shift.objects.filter(branch=branch).last()
                        emp_total_income_orders = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.representative_employee).exclude(id=order.id).aggregate(sum=Sum('total_ex_vat')).get('sum')
                        if emp_total_income_orders is None:
                            emp_total_income_orders = 0
                        # emp_total_income_tips = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=[last_shift_date.start_at,datetime.now()]).filter(employee=order.employee).exclude(id=order.id).aggregate(sum=Sum('tips')).get('sum')
                        # if emp_total_income_tips is None:
                        #     emp_total_income_tips = 0
                        emp_total_income = Decimal(emp_total_income_orders) #+ Decimal(emp_total_income_tips)

                        target = order.representative_employee.total_income_target
                        last_shift_date = Shift.objects.filter(branch=branch).last()

                        if Decimal(emp_total_income) > Decimal(target):
                            extra_income = Decimal(emp_total_income) - Decimal(target)
                            try:
                                current_commission_amount = Commission.objects.filter(employee=order.representative_employee).filter(shift=last_shift).first()
                            except Commission.DoesNotExist:
                                current_commission_amount = None

                            try:
                                current_commission_amount_archive = CommissionArchive.objects.filter(employee=order.representative_employee).filter(shift=last_shift).first()
                            except CommissionArchive.DoesNotExist:
                                current_commission_amount_archive = None

                            if(current_commission_amount):
                                employee_commission = round(Decimal(extra_income) * Decimal(order.representative_employee.total_income_commission) / 100,2)
                                current_commission_amount.commission_amount= employee_commission
                                current_commission_amount.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                                current_commission_amount.shift = last_shift
                                current_commission_amount.save()

                                current_commission_amount_archive.commission_amount=Decimal(employee_commission)
                                current_commission_amount_archive.remaining=round(Decimal(current_commission_amount.commission_amount) - Decimal(current_commission_amount.paid_amount),2)
                                current_commission_amount_archive.shift = last_shift
                                current_commission_amount_archive.save()

                            else:
                                # there is work here to recalculate orders
                                employee_commission = round(Decimal(extra_income) * Decimal(order.representative_employee.total_income_commission) / 100,2)
                                commission = Commission()
                                commission.commission_amount = employee_commission
                                commission.paid_amount = 0
                                commission.remaining = employee_commission
                                commission.employee = order.representative_employee
                                commission.branch = branch
                                commission.shift = last_shift
                                commission.save()

                                commission_archive = CommissionArchive()
                                commission_archive.commission_amount = employee_commission
                                commission_archive.paid_amount = 0
                                commission_archive.remaining = employee_commission
                                commission_archive.employee = order.representative_employee
                                commission_archive.branch = branch
                                commission_archive.shift = last_shift
                                commission_archive.commission = commission
                                commission_archive.save()
                        else:
                            emp_target_record = Commission.objects.filter(branch=branch).filter(employee=order.representative_employee).filter(shift=last_shift).last()
                            if emp_target_record is not None:
                                emp_target_record.delete()
                                emp_target_record_archive = CommissionArchive.objects.filter(branch=branch).filter(shift=last_shift).filter(employee=order.representative_employee).filter(commission=emp_target_record).last()
                                emp_target_record_archive.delete()

        order.status="deleted"
        order.save()
        messages.success(request, _("order deleted successfully"))
        return redirect("orders")


    context = {
        'order' : order
    }
    return render(request, 'orders/delete_confirm.html', context)

############################################################# get invoice pdf #############################################################################
@login_required(login_url='/members/login_user')
def get_invoice(request,pk):
    try:
        order = Order.objects.get(id=pk)
        # Reusable permission check
    # =======================
        deny = check_branch_access(request, order)
        if deny: return deny
    except Order.DoesNotExist:
        HttpResponse('505 order not found')
#------------------------------------------------------------- TLV (Tag Length Value) encryptions --------------------------------------------
    fatoora_obj = Fatoora(
        seller_name=order.branch.salon.name,
        tax_number=order.branch.salon.tax_number, # or "1234567891"
        invoice_date=order.date_created.strftime("%Y-%m-%d %H:%M"),
        total_amount=order.total, # or 100.0, 100.00, "100.0", "100.00"
        tax_amount=order.vat_amount, # or 15.0, 15.00, "15.0", "15.00"
    )
    base_tlv = fatoora_obj.base64
#---------------------------------------------------------------------------------------------------------------------------------------------
    total_no_vat = Decimal(order.total)
    total_no_vat_no_discount = total_no_vat + Decimal(order.discount)
    template_path='orders/invoice.html'
    # cashier_name = request.user.first_name +" "+ request.user.last_name
    s_total=0
    p_total=0
    services_total=0
    order_services = OrderService.objects.filter(order=order)
    order_products = OrderProduct.objects.filter(order=order)
    if order_services:
        for order_service in order_services:
            s_total = s_total + (Decimal(order_service.sale_price)*order_service.quantity)
    if order_products:
        for order_product in order_products:
            p_total = p_total + Decimal(order_product.sale_price)

    services_total = s_total + p_total

    context={
        'order':order,
        'total_no_vat':total_no_vat,
        'total_no_vat_no_discount':total_no_vat_no_discount,
        'link': request.build_absolute_uri(),
        'cashier_name': order.user.first_name+" "+order.user.last_name,
        'base_tlv':base_tlv,
        'services_total':services_total,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="'+order.invoice_no+'"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response
############################################################# show invoice #############################################################################
@login_required(login_url='/members/login_user')
def show_invoice(request,pk):
    try:
        order = Order.objects.get(id=pk)
    # Reusable permission check
    # =======================
        deny = check_branch_access(request, order)
        if deny: return deny
    except Order.DoesNotExist:
        HttpResponse('505 order not found')
#------------------------------------------------------------- TLV --------------------------------------------
    fatoora_obj = Fatoora(
        seller_name=order.branch.salon.name,
        tax_number=order.branch.salon.tax_number, # or "1234567891"
        invoice_date=order.date_created.strftime("%Y-%m-%d %H:%M"),
        total_amount=order.total, # or 100.0, 100.00, "100.0", "100.00"
        tax_amount=order.vat_amount, # or 15.0, 15.00, "15.0", "15.00"
    )
    base_tlv = fatoora_obj.base64
#--------------------------------------------------------------------------------------------------------------
    total_no_vat = Decimal(order.total)
    total_no_vat_no_discount = total_no_vat + Decimal(order.discount)
    # cashier_name = request.user.first_name +" "+ request.user.last_name
    s_total=0
    p_total=0
    services_total=0
    order_services = OrderService.objects.filter(order=order)
    order_products = OrderProduct.objects.filter(order=order)
    if order_services:
        for order_service in order_services:
            s_total = s_total + (Decimal(order_service.sale_price)*order_service.quantity)
    if order_products:
        for order_product in order_products:
            p_total = p_total + Decimal(order_product.sale_price)

    services_total = s_total + p_total

    context={
        'order':order,
        'total_no_vat':total_no_vat,
        'total_no_vat_no_discount':total_no_vat_no_discount,
        'link': request.build_absolute_uri(),
        'cashier_name': order.user.first_name+" "+order.user.last_name,
        'base_tlv':base_tlv,
        'services_total':services_total,
        }
    print("link is",request.build_absolute_uri().replace("get_invoice","show_invoice"))
    return render(request,'orders/invoice.html',context)
##############################################################Shift view##############################################################
@login_required(login_url='/members/login_user')
def start_shift(request):

    return render(request,'start_shift.html',{})

@login_required(login_url='/members/login_user')
def perform_start_shift(request):
    branch= Branch.objects.get(id=request.session['branch_id'])
    shift = Shift()
    shift.start_at = datetime.now()
    shift.branch = branch
    shift.save()
    print("saaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaved")
    return redirect("create_order")


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='employees_commissions')
def commissions(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=user_branch.id).filter(groups__name__in=["cashier"]).first()
    last_shift_date = Shift.objects.filter(branch=user_branch).last()
    commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(last_shift_date.start_at,datetime.now() )).order_by("-date","employee")
    # target_commissions = TargetCommission.objects.filter(branch=user_branch).filter(date__range=(last_shift_date.start_at,datetime.now() )).order_by("-date","employee")
    context={
        'commissions': commissions,
        # 'target_commissions': target_commissions,
        'user': request.user,
        'cashier': cashier,
    }
    return render(request,'commissions/index.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='employees_commissions')
@transaction.atomic
def update_commission(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    last_shift = Shift.objects.filter(branch=user_branch).last()
    if last_shift.end_at is None:
        commission = Commission.objects.filter(branch=user_branch).get(id=pk)
        commission_archive = CommissionArchive.objects.filter(branch=user_branch).get(commission=commission)
        amount_to_add = request.POST['amount_to_add']
        if Decimal(amount_to_add) > Decimal(commission.remaining):
            messages.error(request, _("amount entered is greater than remaining amount for this employee"))
            return redirect('commissions')
        commission.paid_amount = Decimal(commission.paid_amount) + Decimal(amount_to_add)
        commission.remaining = Decimal(commission.remaining) - Decimal(amount_to_add)
        commission.save()

        commission_archive.paid_amount = Decimal(commission_archive.paid_amount) + Decimal(amount_to_add)
        commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(amount_to_add)
        commission_archive.save()

        request.user.cashier_cash -= Decimal(amount_to_add)
        request.user.save()
        messages.success(request, _("commission amount added successfully"))
        return redirect('commissions')
    else:
        messages.success(request, _("you can not edit commissions because shift is closed, try to reopen the last shift to be able to edit"))
        return redirect('commissions')


# @login_required(login_url='/members/login_user')
# def update_target_commission(request,pk):
#     user_branch = Branch.objects.get(id=request.session['branch_id'])
#     last_shift = Shift.objects.filter(branch=user_branch).last()
#     if last_shift.end_at is None:
#         commission = TargetCommission.objects.get(id=pk)
#         commission_archive = TargetCommissionArchive.objects.get(commission=commission)
#         amount_to_add = request.POST['amount_to_add']
#         if Decimal(amount_to_add) > Decimal(commission.remaining):
#             messages.error(request, _("amount entered is greater than remaining amount for this employee"))
#             return redirect('commissions')
#         commission.paid_amount = Decimal(commission.paid_amount) + Decimal(amount_to_add)
#         commission.remaining = Decimal(commission.remaining) - Decimal(amount_to_add)
#         commission.save()

#         commission_archive.paid_amount = Decimal(commission_archive.paid_amount) + Decimal(amount_to_add)
#         commission_archive.remaining = Decimal(commission_archive.remaining) - Decimal(amount_to_add)
#         commission_archive.save()

#         request.user.cashier_cash -= Decimal(amount_to_add)
#         request.user.save()
#         messages.success(request, _("commission amount added successfully"))
#         return redirect('commissions')
#     else:
#         messages.success(request, _("you can not edit commissions because shift is closed, try to reopen the last shift to be able to edit"))
#         return redirect('commissions')

    ##############################################################select branch view##############################################################
@login_required(login_url='/members/login_user')
def branches_list(request):
    user = request.user
    user_branch_ids = user.branch_ids or []  # JSON field containing branch IDs
    today = date.today()


    from django.db.models import Q

    tenant_schema = getattr(getattr(request, "tenant", None), "schema_name", None)
    if tenant_schema and tenant_schema != "public":
        with schema_context(tenant_schema):
            if "main_branch" in connection.introspection.table_names():
                assigned_branches = Branch.objects.filter(id__in=user_branch_ids)
                branches = list(
                    assigned_branches.filter(status=True).filter(
                        Q(date_to__isnull=True) | Q(date_to__gte=today)
                    )
                )
                expired_branches = list(assigned_branches.filter(date_to__isnull=False, date_to__lt=today))
            else:
                branches = []
                expired_branches = []
    else:
        assigned_branches = Branch.objects.filter(id__in=user_branch_ids)
        branches = list(
            assigned_branches.filter(status=True).filter(
                Q(date_to__isnull=True) | Q(date_to__gte=today)
            )
        )
        expired_branches = list(assigned_branches.filter(date_to__isnull=False, date_to__lt=today))

    latest_expired_branch = sorted(
        expired_branches,
        key=lambda branch: branch.date_to or date.min,
        reverse=True,
    )[0] if expired_branches else None
    support_whatsapp_number = getattr(settings, "SUPPORT_WHATSAPP_NUMBER", "966506639127")
    language_cookie_name = getattr(settings, "LANGUAGE_COOKIE_NAME", "django_language")
    selected_language = request.COOKIES.get(language_cookie_name) or request.session.get("_language")
    salon_logo_url = None
    salon = getattr(user, "user_salon", None)
    if salon and salon.logo:
        try:
            salon_logo_url = salon.logo.url
        except Exception:
            salon_logo_url = None

    if getattr(settings, "IS_PRODUCTION", True):
        public_login_url = "https://app.srbapp.com/login_user/"
    else:
        public_base_url = getattr(settings, "FRONTEND_BASE_URL", "http://localhost:8000")
        public_login_url = f"{public_base_url.rstrip('/')}/login_user/"

    context = {
        "user_branches": branches,
        "user": user,
        "salon_logo_url": salon_logo_url,
        "subscription_expired": bool(user_branch_ids) and not branches and bool(expired_branches),
        "expired_until": latest_expired_branch.date_to if latest_expired_branch else None,
        "expired_branch": latest_expired_branch,
        "support_whatsapp_url": f"https://wa.me/{support_whatsapp_number}",
        "public_login_url": public_login_url,
        "use_english": selected_language == "en",
    }
    return render(request, "authenticate/select_branch.html", context)


@login_required(login_url='/members/login_user')
def subscription_payment(request):
    selected_language = request.GET.get("lang") or request.POST.get("lang")
    available_languages = {code for code, _name in getattr(settings, "LANGUAGES", [])}
    if selected_language in available_languages:
        translation.activate(selected_language)
        request.LANGUAGE_CODE = selected_language
    else:
        selected_language = getattr(request, "LANGUAGE_CODE", None) or translation.get_language() or "ar"

    user = request.user
    user_branch_ids = user.branch_ids or []
    branch_id = request.GET.get("branch_id")
    package_id = request.POST.get("package_id") or request.GET.get("package_id")
    subscription_type = request.POST.get("subscription_type") or request.GET.get("subscription_type")
    valid_subscription_types = {Salon.SUBSCRIPTION_MONTHLY, Salon.SUBSCRIPTION_SECONDARY}
    if subscription_type not in valid_subscription_types:
        subscription_type = getattr(getattr(user, "user_salon", None), "subscription_type", None) or Salon.SUBSCRIPTION_MONTHLY
    today = date.today()
    tenant_schema = getattr(getattr(request, "tenant", None), "schema_name", None)
    branch = None
    if tenant_schema and tenant_schema != "public":
        with schema_context(tenant_schema):
            if "main_branch" in connection.introspection.table_names():
                assigned_branches = Branch.objects.filter(id__in=user_branch_ids)
                if branch_id and str(branch_id).isdigit():
                    branch = assigned_branches.filter(id=branch_id).first()
                if not branch:
                    branch = assigned_branches.filter(date_to__isnull=False, date_to__lt=today).order_by("-date_to").first()
    else:
        assigned_branches = Branch.objects.filter(id__in=user_branch_ids)
        if branch_id and str(branch_id).isdigit():
            branch = assigned_branches.filter(id=branch_id).first()
        if not branch:
            branch = assigned_branches.filter(date_to__isnull=False, date_to__lt=today).order_by("-date_to").first()
    if not branch:
        return redirect("branches_list")

    from members.models import Package
    from subscriptions.models import Notification, Payments, Subscription

    salon_id = user.user_salon_id
    with schema_context("public"):
        subscription = (
            Subscription.objects.select_related("package")
            .filter(salon_id=salon_id, branch_id=branch.id)
            .order_by("-date_to", "-created_at")
            .first()
        )
        package = Package.objects.filter(id=package_id, show_on_picker=True).first() if str(package_id or "").isdigit() else None
        if not package:
            package = subscription.package if subscription and subscription.package_id else None
        if not package:
            package = Package.objects.filter(show_on_picker=True).order_by("sort_order", "price").first()

        picker_packages = Package.objects.filter(show_on_picker=True).order_by("sort_order", "price", "name")
        package_options_qs = []
        for access_level in (Package.ACCESS_BASIC, Package.ACCESS_PREMIUM):
            option = picker_packages.filter(access_level=access_level).first()
            if option:
                package_options_qs.append(option)
        if len(package_options_qs) < 2:
            for option in picker_packages:
                if option not in package_options_qs:
                    package_options_qs.append(option)
                if len(package_options_qs) == 2:
                    break

        price = package.secondary_display_price if package and subscription_type == Salon.SUBSCRIPTION_SECONDARY else (package.price if package else Decimal("0"))
        tax_percent = Decimal(str(getattr(settings, "KSA_VAT", 15)))
        tax_amount = (price * tax_percent / Decimal("100")).quantize(Decimal("0.01"))
        total = price + tax_amount

        if request.method == "POST":
            method = request.POST.get("payment_method") or "bank_transfer"
            reference = (request.POST.get("reference") or "").strip()
            is_manual_review = method == Payments.METHOD_BANK_TRANSFER
            subscription_days = 365 if subscription_type == Salon.SUBSCRIPTION_SECONDARY else (getattr(package, "days", None) or 30)
            starts_at = today
            expires_at = starts_at + timedelta(days=subscription_days)
            subscription = Subscription.objects.create(
                salon_id=salon_id,
                branch_id=branch.id,
                date_from=starts_at,
                date_to=expires_at,
                price=price,
                tax=tax_amount,
                total=total,
                paid=Decimal("0") if is_manual_review else total,
                package=package,
                support=user,
            )
            salon = Salon.objects.filter(id=salon_id).first()
            if salon and package and not is_manual_review:
                salon.subscription_plan = package.access_level
                salon.subscription_type = subscription_type
                salon.crm_enabled = package.access_level == Salon.PLAN_PREMIUM
                salon.booking_enabled = package.access_level == Salon.PLAN_PREMIUM
                salon.save(update_fields=[
                    "subscription_plan",
                    "subscription_type",
                    "crm_enabled",
                    "booking_enabled",
                ])
            payment = Payments.objects.create(
                subscription=subscription,
                amount=total,
                branch_id=branch.id,
                support=user,
                payment_method=method,
                status=Payments.STATUS_PENDING_REVIEW if is_manual_review else Payments.STATUS_PAID,
                reference=reference,
                receipt_file=request.FILES.get("receipt_file"),
                card_brand=(request.POST.get("card_brand") or "").strip()[:30],
                card_last4=(request.POST.get("card_last4") or "").strip()[-4:],
                metadata={
                    "gateway_phone": (request.POST.get("gateway_phone") or "").strip(),
                    "gateway_note": (request.POST.get("gateway_note") or "").strip(),
                },
            )
            Notification.objects.create(
                title=_("Payment request"),
                body=_("A customer submitted a bank transfer receipt for subscription activation.") if is_manual_review else _("A customer completed subscription payment and the branch was activated."),
                scope=Notification.SCOPE_SRB,
                notification_type=Notification.TYPE_FINANCE,
                priority=Notification.PRIORITY_INFO if is_manual_review else Notification.PRIORITY_SUCCESS,
                salon_id=salon_id,
                branch_id=branch.id,
                metadata={
                    "branch_name": branch.name,
                    "package_id": package.id if package else None,
                    "payment_method": method,
                    "payment_status": payment.status,
                    "subscription_type": subscription_type,
                    "reference": reference,
                    "receipt_file": payment.receipt_file.name if payment.receipt_file else "",
                    "card_brand": payment.card_brand,
                    "card_last4": payment.card_last4,
                    "amount": str(total),
                    "subscription_id": subscription.id,
                    "date_to": expires_at.isoformat(),
                },
            )

            if not is_manual_review:
                with schema_context(user.user_salon.schema_name):
                    Branch.objects.filter(id=branch.id).update(
                        date_from=starts_at,
                        date_to=expires_at,
                        status=True,
                    )

            if is_manual_review:
                review_message = (
                    "تم ارسال تأكيد الدفع. سيتم التأكد من تفاصيل التحويل من قبل فريق سرب والمتابعة خلال ايام للتفعيل."
                    if selected_language == "ar"
                    else "Payment confirmation has been sent. The SRB team will verify the transfer details and follow up within a few days for activation."
                )
                messages.success(request, review_message)
                return redirect(f"{reverse('subscription_payment')}?{urlencode({'branch_id': branch.id, 'package_id': package.id if package else '', 'subscription_type': subscription_type, 'lang': selected_language})}")

            messages.success(request, _("Payment completed successfully. Your salon has been reactivated."))
            return redirect("index")

    package_options = []
    for option in package_options_qs:
        option_price = option.secondary_display_price if subscription_type == Salon.SUBSCRIPTION_SECONDARY else option.price
        package_options.append({
            "package": option,
            "price": option_price,
            "is_selected": bool(package and option.id == package.id),
            "select_url": f"{reverse('subscription_payment')}?{urlencode({'branch_id': branch.id, 'package_id': option.id, 'subscription_type': subscription_type, 'lang': selected_language})}",
        })

    context = {
        "branch": branch,
        "subscription": subscription,
        "package": package,
        "package_options": package_options,
        "price": price,
        "tax_amount": tax_amount,
        "total": total,
        "tax_percent": tax_percent,
        "subscription_type": subscription_type,
        "change_package_url": f"{reverse('renew_subscription_package')}?{urlencode({'branch_id': branch.id, 'lang': selected_language})}",
        "bank_name": getattr(settings, "SRB_BANK_NAME", "SRB Bank Account"),
        "bank_account_name": getattr(settings, "SRB_BANK_ACCOUNT_NAME", "SRB APP"),
        "bank_iban": getattr(settings, "SRB_BANK_IBAN", "SA00 0000 0000 0000 0000 0000"),
        "selected_language": selected_language,
    }
    return render(request, "subscriptions/payment.html", context)


@login_required(login_url='/members/login_user')
def renew_subscription_package(request):
    selected_language = request.GET.get("lang")
    available_languages = {code for code, _name in getattr(settings, "LANGUAGES", [])}
    if selected_language in available_languages:
        translation.activate(selected_language)
        request.LANGUAGE_CODE = selected_language
    else:
        selected_language = getattr(request, "LANGUAGE_CODE", None) or translation.get_language() or "ar"

    user = request.user
    user_branch_ids = user.branch_ids or []
    branch_id = request.GET.get("branch_id")
    tenant_schema = getattr(getattr(request, "tenant", None), "schema_name", None)
    branch = None
    if branch_id and str(branch_id).isdigit():
        if tenant_schema and tenant_schema != "public":
            with schema_context(tenant_schema):
                if "main_branch" in connection.introspection.table_names():
                    branch = Branch.objects.filter(id=branch_id, id__in=user_branch_ids).first()
        else:
            branch = Branch.objects.filter(id=branch_id, id__in=user_branch_ids).first()
    if not branch:
        return redirect("branches_list")

    from subscriptions.views import build_package_picker_items

    return render(
        request,
        "subscriptions/choose_plan.html",
        {
            "plan_items": build_package_picker_items(),
            "renewal_mode": True,
            "renewal_branch": branch,
            "renewal_branch_id": branch.id,
            "renewal_payment_url": reverse("subscription_payment"),
            "selected_language": selected_language,
        },
    )

@login_required(login_url='/members/login_user')
def select_branch(request, pk):
    # Branch exists only inside tenant schema
    tenant_schema = getattr(getattr(request, "tenant", None), "schema_name", None)
    if tenant_schema and tenant_schema != "public":
        with schema_context(tenant_schema):
            branch = get_object_or_404(Branch, id=pk)
    else:
        branch = get_object_or_404(Branch, id=pk)

    # User allowed branches (JSON field in public user)
    user_branch_ids = request.user.branch_ids or []

    # Authorization check
    if branch.id not in user_branch_ids:
        logout(request)
        messages.error(request, "Unauthorized branch selection.")
        return redirect("login")

    # ✅ Store session data (unchanged logic)
    request.session["branch_id"] = branch.id
    request.session["branch_name"] = branch.name

    # user_salon is public FK → safe to use
    request.session["salon"] = request.user.user_salon.id
    request.session["salon_name"] = request.user.user_salon.name
    request.session["salon_logo"] = ""
    if request.user.user_salon.logo:
        try:
            request.session["salon_logo"] = request.user.user_salon.logo.url
        except Exception:
            request.session["salon_logo"] = ""

    request.session.modified = True

    # Redirect to tenant dashboard
    return redirect("/dashboard")
# def select_branch(request,pk):
#     branch=Branch.objects.get(id=pk)
#     if branch not in request.user.branch.all():
#         logout(request)
#         messages.error(request, "Unauthorized branch selection.")
#         return redirect("login")
#     request.session['branch_id'] = branch.id
#     request.session['branch_name'] = branch.name
#     request.session['salon'] = request.user.salon.id
#     request.session['salon_name'] = request.user.salon.name
    #---------------------------------------------------------------------------------------------------------------------------------------------
    # return redirect("index")

@login_required(login_url='/members/login_user')
@transaction.atomic
def perform_end_shift(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shift = Shift.objects.filter(branch=user_branch).filter(end_at=None).order_by('-start_at').first()
    if shift:
        shift.end_at = datetime.now()
        shift.save()

        #--------------------------------------------------apply changes to cashier cash progress model--------------------------------------

        last_cashier_cash_progress = CashierCashProgress.objects.filter(branch=user_branch).order_by('-date').first()
        if last_cashier_cash_progress:
            start_cash_amount = last_cashier_cash_progress.current_cash_amount
        else:
            start_cash_amount = 0
        cashier_cash_progress = CashierCashProgress()
        cashier_cash_progress.start_cash_amount = start_cash_amount
        income_amount_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).filter(payment_method="cash").aggregate(sum=Sum(F('total_ex_vat') + F("vat_amount") - F('tips'), output_field=FloatField())).get('sum')
        cash_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).filter(tips_payment_method="cash").aggregate(sum=Sum("tips")).get('sum')
        if cash_tips is None:
            cash_tips = 0
        if income_amount_orders is None:
            income_amount_orders = 0
        income_amount = Decimal(income_amount_orders) + Decimal(cash_tips)
        if income_amount is not None:
            cashier_cash_progress.income_amount = income_amount
        else:
            cashier_cash_progress.income_amount = 0

        total_purchases_amount = Purchase.objects.filter(branch=user_branch).filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("total")).get('sum')
        if total_purchases_amount is not None:
            cashier_cash_progress.purchases_amount = total_purchases_amount
        else:
            cashier_cash_progress.purchases_amount = 0

        total_incidental_purchases_amount = IncidentalPurchase.objects.filter(branch=user_branch).filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum(F("total"))).get('sum')
        if total_incidental_purchases_amount is not None:
            cashier_cash_progress.Incidental_purchases_amount = total_incidental_purchases_amount
        else:
            cashier_cash_progress.Incidental_purchases_amount = 0

        total_paid_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("paid_amount")).get('sum')
        # total_paid_target_commissions = TargetCommissionArchive.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("paid_amount")).get('sum')
        # if total_paid_target_commissions is None:
        #     total_paid_target_commissions = 0

        # final_total_paid_commissions = Decimal(total_paid_commissions) + Decimal(total_paid_target_commissions)
        if total_paid_commissions is not None:
            cashier_cash_progress.paid_commissions_amount = total_paid_commissions
        else:
            cashier_cash_progress.paid_commissions_amount = 0
        cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
        cashier_cash_progress.shift = shift
        cashier_cash_progress.branch = user_branch
        cashier_cash_progress.date= shift.end_at
        cashier_cash_progress.save()

        #--------------------------------------------------apply changes to branch credit progress model--------------------------------------

        last_branch_credit_progress = BranchCreditProgress.objects.filter(branch=user_branch).order_by('-date').first()
        if last_branch_credit_progress:
            start_credit_amount = last_branch_credit_progress.final_credit
        else:
            start_credit_amount = 0
        branch_credit_progress = BranchCreditProgress()
        branch_credit_progress.date = shift.end_at
        branch_credit_progress.start_credit_amount = start_credit_amount

        cash_payment_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).filter(payment_method="cash").aggregate(sum=Sum(F('total_ex_vat') - F('tips'), output_field=FloatField())).get('sum')
        if cash_payment_orders is None:
            cash_payment_orders = 0
        cash_payment_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).filter(tips_payment_method="cash").aggregate(sum=Sum("tips")).get('sum')
        if cash_payment_tips is None:
            cash_payment_tips = 0

        cash_payment_total = Decimal(cash_payment_orders) + Decimal(cash_payment_tips)
        if cash_payment_total is not None:
            branch_credit_progress.cash_payment_total = cash_payment_total
        else:
            branch_credit_progress.cash_payment_total = 0


        credit_payment_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).filter(payment_method="online").aggregate(sum=Sum(F('total_ex_vat') - F('tips'), output_field=FloatField())).get('sum')
        if credit_payment_orders is None:
            credit_payment_orders = 0

        credit_payment_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).filter(tips_payment_method="online").aggregate(sum=Sum("tips")).get('sum')
        if credit_payment_tips is None:
            credit_payment_tips = 0

        credit_payment_total = Decimal(credit_payment_orders) + Decimal(credit_payment_tips)

        if credit_payment_total is not None:
            branch_credit_progress.credit_payment_total = credit_payment_total
        else:
            branch_credit_progress.credit_payment_total = 0

        total_income_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("total_ex_vat")).get('sum')
        total_income_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("tips")).get('sum')
        if total_income_orders:
            total_income = Decimal(total_income_orders)
        else:
            total_income = 0
        branch_credit_progress.total_income = total_income

        total_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("commission_amount")).get('sum')
        branch_credit_progress.total_commissions = total_commissions

        total_paid_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("paid_amount")).get('sum')
        if total_paid_commissions is not None:
            branch_credit_progress.total_paid_commissions = total_paid_commissions
        else:
            branch_credit_progress.total_paid_commissions = 0

        total_remaining_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("remaining")).get('sum')
        if total_remaining_commissions is not None:
            branch_credit_progress.total_remaining_commissions = total_remaining_commissions
        else:
            branch_credit_progress.total_remaining_commissions = 0


        total_purchases_amount = Purchase.objects.filter(branch=user_branch).filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("total")).get('sum')
        if total_purchases_amount is not None:
            branch_credit_progress.total_purchases_amount = total_purchases_amount
        else:
            branch_credit_progress.total_purchases_amount = 0

        total_incidental_purchases_amount = IncidentalPurchase.objects.filter(branch=user_branch).filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum(F("total"))).get('sum')
        if total_incidental_purchases_amount is not None:
            branch_credit_progress.total_incidental_purchases_amount = total_incidental_purchases_amount
        else:
            branch_credit_progress.total_incidental_purchases_amount = 0

        credit = Decimal(branch_credit_progress.cash_payment_total) - Decimal(branch_credit_progress.total_paid_commissions) - Decimal(branch_credit_progress.total_remaining_commissions) - Decimal(branch_credit_progress.total_purchases_amount) - Decimal(branch_credit_progress.total_incidental_purchases_amount)
        branch_credit_progress.credit = credit

        final_credit = Decimal(start_credit_amount) + Decimal(credit)
        branch_credit_progress.final_credit = final_credit

        branch_credit_progress.shift = shift
        branch_credit_progress.branch = user_branch
        branch_credit_progress.date = shift.end_at
        branch_credit_progress.save()

        #------------------------------------------------- fill days report data ---------------------------------------
        total_invoices = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).count()
        total_income_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("total")).get('sum')
        if total_income_orders is None:
            total_income_orders  = 0
        total_income_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("tips")).get('sum')
        if total_income_tips is None:
            total_income_tips  = 0
        total_income = Decimal(total_income_orders)# + Decimal(total_income_tips)
        total_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("commission_amount")).get('sum')
        day_report = DaysReport()
        day_report.shift_start_at = shift.start_at
        day_report.shift_end_at = shift.end_at
        day_report.total_invoices = total_invoices
        day_report.total_income = total_income
        day_report.total_commissions = total_commissions
        day_report.total_purchases = total_purchases_amount
        day_report.total_incidental_purchases = total_incidental_purchases_amount
        day_report.branch = user_branch
        day_report.save()



        #------------------------------------------------- fill employee credit data ---------------------------------------
        employees = Employee.objects.filter(branch=user_branch)
        for employee in employees:
            item = "commission"
            remaining_commissions = Commission.objects.filter(branch=user_branch).filter(employee=employee).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("remaining")).get('sum')
            if remaining_commissions is None:
                remaining_commissions = 0
            debitor = 0

            employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
            if employee_final_credit is not None:
                start_credit_amount = employee_final_credit.final_credit
            else:
                start_credit_amount = 0.00
            employee_credit = EmployeeCredit()
            employee_credit.date = shift.end_at
            employee_credit.current_credit = start_credit_amount
            employee_credit.item = item
            employee_credit.creditor = Decimal(remaining_commissions)
            employee_credit.debitor = debitor
            employee_credit.final_credit = Decimal(start_credit_amount) + Decimal(remaining_commissions) - Decimal(debitor)
            employee_credit.branch = user_branch
            employee_credit.employee = employee
            employee_credit.shift = shift
            employee_credit.save()
        #-------------------------------------------------------------------------------------------------------------------

        start_shift_datetime = shift.start_at
        day = start_shift_datetime.strftime("%A")
        end_shift_datetime = shift.end_at
        commissions = Commission.objects.values("employee").filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at )).annotate(paid_value=Sum("paid_amount"),remaining_value=Sum("remaining"))
        orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).order_by("date_created")
        employees = Employee.objects.filter(branch=user_branch).exclude(position = "branch manager")
        totals = Order.objects.values("employee").filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).annotate(total_cash=Sum(Case(When(payment_method="cash",then=F("total")),default=0,output_field=FloatField())),total_online=Sum(Case(When(payment_method="online",then=F("total")),default=0,output_field=FloatField()))).annotate(total_amount=Sum(F("total_ex_vat")),total_commissions=Sum(F("employee_commission")),total_invoices=Count("id"))
        total_income_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("total")).get('sum')
        if total_income_orders is None:
            total_income_orders = 0
        total_income_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("tips")).get('sum')
        if total_income_tips is None:
            total_income_tips = 0
        total_income = Decimal(total_income_orders) + Decimal(total_income_tips)
        cash_total_amount = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum(Case(When(payment_method="cash",then=F("total")),default=0,output_field=FloatField()))).get('sum')
        online_total_amount = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum(Case(When(payment_method="online",then=F("total")),default=0,output_field=FloatField()))).get('sum')
        total_vat = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("vat_amount")).get('sum')
        if total_vat is None:
            total_vat = 0
        # if total_income_orders:
        income_without_vat = Decimal(total_income_orders) - Decimal(total_vat)
        # else:
            # income_without_vat = 0
        total_commissions = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("employee_commission")).get('sum')
        total_paid_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("paid_amount")).get('sum')
        total_remaining_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(shift.start_at,shift.end_at)).aggregate(sum=Sum("remaining")).get('sum')
        # cashier_cash = request.user.cashier_cash
        cashier_cash_progress = CashierCashProgress.objects.get(shift=shift)
        cashier_cash = cashier_cash_progress.current_cash_amount
        cashier_name = request.user.first_name +" "+ request.user.last_name

        user = request.user
        user.cashier_cash = cashier_cash_progress.current_cash_amount
        user.save()
        if request.user.groups.filter(name="cashier").exists():
            user = request.user
            user.cashier_cash = cashier_cash_progress.current_cash_amount
            user.save()
        else:
            cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=user_branch.id).filter(groups__name__in=['cashier']).first()
            cashier.cashier_cash = cashier_cash_progress.current_cash_amount
            cashier.save()


        # template_path='commissions/report.html'


        context={
            'employees':employees,
            'orders': orders,
            'totals':totals,
            'commissions':commissions,
            'start_shift_datetime':start_shift_datetime,
            'end_shift_datetime':end_shift_datetime,
            'day':_(day),
            'total_income':total_income,
            'cash_total_amount':cash_total_amount,
            'online_total_amount':online_total_amount,
            'total_vat':total_vat,
            'income_without_vat':income_without_vat,
            'total_commissions':total_commissions,
            'total_paid_commissions':total_paid_commissions,
            'total_remaining_commissions':total_remaining_commissions,
            'total_purchases_amount':total_purchases_amount,
            'total_incidental_purchases_amount':total_incidental_purchases_amount,
            'cashier_cash':cashier_cash,
            'cashier_name':cashier_name,
            'user':request.user
        }
        # response = HttpResponse(content_type='application/pdf')
        # response['Content-Disposition'] = 'filename="commission_report"' #open only
        # # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
        # template=get_template(template_path)
        # html=template.render(context)
        # httpConfig.save_keys('nosslcheck', True)
        # pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

        # if pisa_status.err:
        #     return HttpResponse('errors'+html)
        # return response
        messages.success(request, day_report.id)
        return redirect("index")
        # return render(request,'commissions/report.html',context)
    else:
        messages.success(request, _("you have already end the shift, please comeback once you start a new shift"))
        return redirect("commissions")


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='cashier_cash_progress')
def cashier_cash_progress(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    # Distinct dates for reference (optional)
    dates = CashierCashProgress.objects.filter(branch=user_branch).values('date__date').distinct()

    # ---------- CLEAR FILTERS ONLY ON FRESH GET ----------
    if request.method == "GET" and not request.GET.get('page'):
        request.session.pop('from_date', None)
        request.session.pop('to_date', None)

    # ---------- SAVE FILTERS ON POST ----------
    if request.method == "POST":
        request.session['from_date'] = request.POST.get("from_date")
        request.session['to_date'] = request.POST.get("to_date")

    from_date = request.session.get('from_date')
    to_date = request.session.get('to_date')

    # ---------- BASE QUERYSET ----------
    progresses_qs = CashierCashProgress.objects.filter(branch=user_branch)

    # ---------- APPLY FILTERS ----------
    if from_date and to_date:
        progresses_qs = progresses_qs.filter(
            date__date__range=[from_date, to_date]
        ).order_by('-date')
    else:
        progresses_qs = progresses_qs.order_by('-date')

    # ---------- PAGINATION ----------
    paginator = Paginator(progresses_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # ---------- CONTEXT ----------
    context = {
        'page_obj': page_obj,
        'cashier_cash_progresses': page_obj.object_list,
        'dates': dates,
        'selected_from_date': from_date,
        'selected_to_date': to_date,
    }

    return render(request, 'cashier/cashier_cash_movement.html', context)


    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    progresses_qs = CashierCashProgress.objects.filter(
        branch=user_branch
    ).order_by('-date')

    paginator = Paginator(progresses_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'cashier_cash_progresses': page_obj.object_list,
        'dates': dates,
    }
    return render(request, 'cashier/cashier_cash_movement.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def branch_credit_progress(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    # Last cashier cash
    last_cashier_cash_progress = CashierCashProgress.objects.filter(
        branch=user_branch
    ).order_by('-date').first()

    last_cashier_cash = last_cashier_cash_progress.current_cash_amount if last_cashier_cash_progress else 0

    # Distinct dates for reference (optional)
    dates = BranchCreditProgress.objects.filter(branch=user_branch).values('date__date').distinct()

    # ---------- CLEAR FILTERS ONLY ON FRESH GET ----------
    if request.method == "GET" and not request.GET.get('page'):
        request.session.pop('from_date', None)
        request.session.pop('to_date', None)

    # ---------- SAVE FILTERS ON POST ----------
    if request.method == "POST":
        request.session['from_date'] = request.POST.get("from_date")
        request.session['to_date'] = request.POST.get("to_date")

    from_date = request.session.get('from_date')
    to_date = request.session.get('to_date')

    # ---------- BASE QUERYSET ----------
    progresses_qs = BranchCreditProgress.objects.filter(branch=user_branch)

    # ---------- APPLY FILTERS ----------
    if from_date and to_date:
        progresses_qs = progresses_qs.filter(
            date__date__range=[from_date, to_date]
        ).order_by('-date')
    else:
        progresses_qs = progresses_qs.order_by('-date')

    # ---------- PAGINATION ----------
    paginator = Paginator(progresses_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # ---------- CONTEXT ----------
    context = {
        'page_obj': page_obj,
        'branch_credit_progresses': page_obj.object_list,
        'dates': dates,
        'last_cashier_cash': last_cashier_cash,
        'selected_from_date': from_date,
        'selected_to_date': to_date,
    }

    return render(request, 'reports/branch_credit_progress.html', context)


    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    # progresses_qs = BranchCreditProgress.objects.filter(
    #     branch=user_branch
    # ).order_by('-date')

    # paginator = Paginator(progresses_qs, 15)
    # page_number = request.GET.get('page')
    # page_obj = paginator.get_page(page_number)

    # context = {
    #     'page_obj': page_obj,
    #     'branch_credit_progresses': page_obj.object_list,
    #     'dates': dates,
    #     'last_cashier_cash': last_cashier_cash,
    # }
    # return render(request, 'reports/branch_credit_progress.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='days_report')
def days_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    first_shift = Shift.objects.filter(branch=user_branch).first()
    now = datetime.now()

    # ---------- CLEAR FILTERS ONLY ON FRESH GET ----------
    if request.method == "GET" and not request.GET.get('page'):
        request.session.pop('from_shift', None)
        request.session.pop('to_shift', None)

    # ---------- SAVE FILTERS ON POST ----------
    if request.method == "POST":
        request.session['from_shift'] = request.POST.get('from_shift')
        request.session['to_shift'] = request.POST.get('to_shift')

    # ---------- LOAD FILTERS FROM SESSION ----------
    from_shift_str = request.session.get('from_shift')
    to_shift_str = request.session.get('to_shift')

    from_dt = parse_arabic_datetime(from_shift_str) if from_shift_str else None
    to_dt = parse_arabic_datetime(to_shift_str) if to_shift_str else None

    # ---------- BASE QUERYSET ----------
    reports_qs = DaysReport.objects.filter(branch=user_branch)

    # ---------- APPLY FILTERS ----------
    if from_dt and to_dt:
        reports_qs = reports_qs.filter(
            shift_start_at__range=[from_dt, to_dt]
        ).order_by('-id')
    else:
        reports_qs = reports_qs.order_by('-id')

    # ---------- PAGINATION ----------
    paginator = Paginator(reports_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # ---------- CONTEXT ----------
    context = {
        'page_obj': page_obj,
        'days_reports': page_obj.object_list,
        'shifts': shifts,
        'first_shift': first_shift,
        'now': now,
        'selected_from_shift': from_shift_str,  # keep string for input value
        'selected_to_shift': to_shift_str,      # keep string for input value
    }

    return render(request, 'commissions/days_report.html', context)






    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    # reports_qs = DaysReport.objects.filter(
    #     branch=user_branch
    # ).order_by('-id')

    # paginator = Paginator(reports_qs, 15)
    # page_number = request.GET.get('page')
    # page_obj = paginator.get_page(page_number)

    # context = {
    #     'page_obj': page_obj,
    #     'days_reports': page_obj.object_list,
    #     'shifts': shifts,
    #     'first_shift': first_shift,
    #     'now': now,
    # }
    # return render(request, 'commissions/days_report.html', context)


@login_required(login_url='/members/login_user')
def get_day_commission_report(request,pk):
    day_report = DaysReport.objects.get(id=pk)
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shift = Shift.objects.filter(branch=user_branch).get(start_at = day_report.shift_start_at)
    start_shift_datetime = day_report.shift_start_at
    day = start_shift_datetime.strftime("%A")
    end_shift_datetime = day_report.shift_end_at
    commissions = CommissionArchive.objects.values("employee").filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime )).annotate(paid_value=Sum("paid_amount"),remaining_value=Sum("remaining"))
    orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).order_by("date_created")

    employees = Employee.objects.filter(branch=user_branch).exclude(position = "branch manager")
    totals = Order.objects.values("employee").filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).annotate(total_cash=Sum(Case(When(payment_method="cash",then=F("total")),default=0,output_field=FloatField())),total_online=Sum(Case(When(payment_method="online",then=F("total")),default=0,output_field=FloatField()))).annotate(total_amount=Sum(F("total_ex_vat")),total_commissions=Sum(F("employee_commission")),total_invoices=Count("id"))
    total_income_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("total")).get('sum')
    total_income_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("tips")).get('sum')
    total_income = Decimal(total_income_orders) + Decimal(total_income_tips)
    cash_total_amount = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(Case(When(payment_method="cash",then=F("total")),default=0,output_field=FloatField()))).get('sum')
    online_total_amount = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(Case(When(payment_method="online",then=F("total")),default=0,output_field=FloatField()))).get('sum')
    total_vat = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("vat_amount")).get('sum')
    if total_income_orders:
        income_without_vat = Decimal(total_income_orders) - Decimal(total_vat)
    else:
        income_without_vat = 0
    total_commissions = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("employee_commission")).get('sum')
    total_purchases_amount = Purchase.objects.filter(branch=user_branch).filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("total")).get('sum')
    total_incidental_purchases_amount = IncidentalPurchase.objects.filter(branch=user_branch).filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("total")).get('sum')
    total_paid_commissions = CommissionArchive.objects.filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("paid_amount")).get('sum')
    total_remaining_commissions = CommissionArchive.objects.filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("remaining")).get('sum')
    # cashier_cash = request.user.cashier_cash
    # cashier = CustomUser.objects.filter(groups__name="cashier").filter(branch = user_branch).first()
    cashier = request.user
    # cashier_cash = cashier.cashier_cash
    cashier_cash_progress = CashierCashProgress.objects.get(shift=shift)
    cashier_cash = cashier_cash_progress.current_cash_amount
    cashier_name = cashier.first_name +" "+ cashier.last_name

    template_path='commissions/report.html'

    if total_purchases_amount is None:
        total_purchases_amount=0
    if total_incidental_purchases_amount is None:
        total_incidental_purchases_amount=0

    context={
        'employees':employees,
        'orders': orders,
        'totals':totals,
        'commissions':commissions,
        'start_shift_datetime':start_shift_datetime,
        'end_shift_datetime':end_shift_datetime,
        'day':_(day),
        'total_income':total_income,
        'cash_total_amount':cash_total_amount,
        'online_total_amount':online_total_amount,
        'total_vat':total_vat,
        'income_without_vat':income_without_vat,
        'total_commissions':total_commissions,
        'total_paid_commissions':total_paid_commissions,
        'total_remaining_commissions':total_remaining_commissions,
        'total_purchases_amount':total_purchases_amount,
        'total_incidental_purchases_amount':total_incidental_purchases_amount,
        'cashier_cash':cashier_cash,
        'cashier_name':cashier_name,
        'user':request.user
    }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="commission_report"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response





############################################################# get purchase invoice pdf #############################################################################
@login_required(login_url='/members/login_user')
def get_purchase_invoice(request,pk):
    try:
        purchase = Purchase.objects.get(id=pk)
    # Reusable permission check
    # =======================
        deny = check_branch_access(request, purchase)
        if deny: return deny
    except Purchase.DoesNotExist:
        HttpResponse('505 purchase not found')
    total_no_vat = Decimal(purchase.total) - Decimal(purchase.vat_amount)
    total_no_vat_no_discount = total_no_vat + Decimal(purchase.discount)
    # template_path='purchases/invoice.html'
    cashier_name = request.user.first_name +" "+ request.user.last_name
    context={
        'purchase':purchase,
        'total_no_vat':total_no_vat,
        'total_no_vat_no_discount':total_no_vat_no_discount,
        'link': request.build_absolute_uri(),
        'cashier_name': cashier_name,
        }
    return render(request,'purchases/invoice.html',context)
    # response = HttpResponse(content_type='application/pdf')
    # response['Content-Disposition'] = 'filename="purchase'+str(purchase.id)+'"' #open only
    # # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    # template=get_template(template_path)
    # html=template.render(context)
    # httpConfig.save_keys('nosslcheck', True)
    # pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    # if pisa_status.err:
    #     return HttpResponse('errors'+html)
    # return response

############################################################# get incidental purchase invoice pdf #############################################################################
@login_required(login_url='/members/login_user')
def get_incidental_purchase_invoice(request,pk):
    try:
        purchase = IncidentalPurchase.objects.get(id=pk)
    # Reusable permission check
    # =======================
        deny = check_branch_access(request, purchase)
        if deny: return deny
    except IncidentalPurchase.DoesNotExist:
        HttpResponse('505 purchase not found')
    total_no_vat = Decimal(purchase.total) - Decimal(purchase.vat_amount)
    total_no_vat_no_discount = total_no_vat + Decimal(purchase.discount)
    template_path='incidental_purchases/invoice.html'
    cashier_name = request.user.first_name +" "+ request.user.last_name
    context={
        'purchase':purchase,
        'total_no_vat':total_no_vat,
        'total_no_vat_no_discount':total_no_vat_no_discount,
        'link': request.build_absolute_uri(),
        'cashier_name': cashier_name,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="purchase'+str(purchase.id)+'"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response
#-----------------------------------------------------------------------------sales report-----------------------------------------------------------------
def parse_arabic_datetime(dt_str):
    if not dt_str:
        return None
    dt_str = dt_str.replace('ص', 'AM').replace('م', 'PM')
    return make_aware(datetime.strptime(dt_str, "%Y-%m-%d %I:%M %p"))

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='sales_report')
def sales_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    base_qs = Order.objects.filter(
        branch=user_branch
    ).exclude(status="deleted")

    # ---------- CLEAR FILTERS ONLY ON FRESH GET ----------
    if request.method == "GET" and not request.GET.get('page'):
        request.session.pop('from_datetime', None)
        request.session.pop('to_datetime', None)

    # ---------- SAVE FILTERS ON POST ----------
    if request.method == "POST":
        request.session['from_datetime'] = request.POST.get("from_datetime")
        request.session['to_datetime'] = request.POST.get("to_datetime")

    from_datetime = request.session.get('from_datetime')
    to_datetime = request.session.get('to_datetime')

    # ---------- APPLY FILTERS OR SHOW ALL ----------
    # DATETIME_FORMAT = "%Y-%m-%d %I:%M %p"
    if from_datetime and to_datetime:
        # from_dt = make_aware(datetime.strptime(from_datetime, DATETIME_FORMAT))
        # to_dt = make_aware(datetime.strptime(to_datetime, DATETIME_FORMAT))
        from_dt = parse_arabic_datetime(from_datetime)
        to_dt = parse_arabic_datetime(to_datetime)


        if from_dt and not from_dt.tzinfo:
            from_dt = make_aware(from_dt)
        if to_dt and not to_dt.tzinfo:
            to_dt = make_aware(to_dt)

        orders_qs = base_qs.filter(
            date_created__range=(from_dt, to_dt)
        ).order_by('-id')
    else:
        orders_qs = base_qs.order_by('-id')

    # ---------- PAGINATION ----------
    paginator = Paginator(orders_qs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'orders': page_obj.object_list,
        'invoices_count': orders_qs.count(),
        'total_vat': orders_qs.aggregate(sum=Sum('vat_amount'))['sum'],
        'total_discount': orders_qs.aggregate(sum=Sum('discount'))['sum'],
        'total_commissions': orders_qs.aggregate(sum=Sum('employee_commission'))['sum'],
        'total_sales': orders_qs.aggregate(sum=Sum('total'))['sum'],
        'total_profit': orders_qs.aggregate(sum=Sum('profit'))['sum'],
        'total_cash': orders_qs.filter(payment_method="cash").aggregate(sum=Sum('total'))['sum'],
        'total_credit': orders_qs.filter(payment_method="online").aggregate(sum=Sum('total'))['sum'],
        'total_cash_tips': orders_qs.filter(
            tips__gt=0, tips_payment_method="cash"
        ).aggregate(sum=Sum('tips'))['sum'],
        'total_credit_tips': orders_qs.filter(
            tips__gt=0, tips_payment_method="online"
        ).aggregate(sum=Sum('tips'))['sum'],
        'from_datetime': from_datetime,
        'to_datetime': to_datetime,
    }

    return render(request, 'orders/sales_report.html', context)



#-----------------------------------------------------------------------------purchases report-----------------------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='products_purchases_report')

def purchases_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    first_shift = shifts.first()
    last_shift = shifts.last()
    now = datetime.now()

    # ---------- CLEAR FILTERS ONLY ON FRESH GET ----------
    if request.method == "GET" and not request.GET.get('page'):
        request.session.pop('from_shift', None)
        request.session.pop('to_shift', None)

    # ---------- SAVE FILTERS ON POST ----------
    if request.method == "POST":
        request.session['from_shift'] = request.POST.get('from_shift')
        request.session['to_shift'] = request.POST.get('to_shift')

    from_shift_str = request.session.get('from_shift')
    to_shift_str = request.session.get('to_shift')

    from_dt = parse_arabic_datetime(from_shift_str) if from_shift_str else None
    to_dt = parse_arabic_datetime(to_shift_str) if to_shift_str else None

    # ---------- BASE QUERYSET ----------
    purchases_qs = Purchase.objects.filter(branch=user_branch)

    # ---------- APPLY FILTERS ----------
    if from_dt and to_dt:
        purchases_qs = purchases_qs.filter(
            date_created__range=[from_dt, to_dt]
        ).order_by('-id')
    else:
        purchases_qs = purchases_qs.order_by('-id')

    # ---------- PAGINATION ----------
    paginator = Paginator(purchases_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # ---------- AGGREGATES ----------
    aggregates = purchases_qs.aggregate(
        invoices_count=Count('id'),
        total_vat=Sum('vat_amount'),
        total_discount=Sum('discount'),
        total_purchases=Sum('total')
    )

    # ---------- CONTEXT ----------
    context = {
        'page_obj': page_obj,
        'purchases': page_obj.object_list,

        # Totals
        'invoices_count': aggregates['invoices_count'],
        'total_vat': aggregates['total_vat'],
        'total_discount': aggregates['total_discount'],
        'total_purchases': aggregates['total_purchases'],

        # Filters
        'shifts': shifts,
        'selected_from_shift': from_shift_str,
        'selected_to_shift': to_shift_str,
        'first_shift': first_shift,
        'last_shift': last_shift,
    }

    return render(request, 'purchases/purchases_report.html', context)


    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    purchases_qs = Purchase.objects.filter(
        branch=user_branch
    ).order_by('-id')

    paginator = Paginator(purchases_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    aggregates = purchases_qs.aggregate(
        invoices_count=Count('id'),
        total_vat=Sum('vat_amount'),
        total_discount=Sum('discount'),
        total_purchases=Sum('total')
    )

    context = {
        'page_obj': page_obj,
        'purchases': page_obj.object_list,

        # Totals
        'invoices_count': aggregates['invoices_count'],
        'total_vat': aggregates['total_vat'],
        'total_discount': aggregates['total_discount'],
        'total_purchases': aggregates['total_purchases'],

        # Filters
        'shifts': shifts,
        'first_shift': first_shift,
        'last_shift': last_shift,
    }
    return render(request, 'purchases/purchases_report.html', context)


    purchases = Purchase.objects.filter(branch=request.session['branch_id']).order_by('-id')
    invoices_count = Purchase.objects.filter(branch=request.session['branch_id']).aggregate(count = Count('id')).get('count')
    total_vat = Purchase.objects.filter(branch=request.session['branch_id']).aggregate(sum = Sum('vat_amount')).get('sum')
    total_discount = Purchase.objects.filter(branch=request.session['branch_id']).aggregate(sum = Sum('discount')).get('sum')
    total_purchases = Purchase.objects.filter(branch=request.session['branch_id']).aggregate(sum = Sum('total')).get('sum')
    current_url = resolve(request.path_info).url_name

    context = {
        'purchases':purchases,
        'invoices_count':invoices_count,
        'total_vat':total_vat,
        'total_discount':total_discount,
        'total_purchases':total_purchases,
        'current_url':current_url,
        'shifts':shifts,
        'first_shift':first_shift,
        'last_shift':last_shift,
    }
    return render(request, 'purchases/purchases_report.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='total_commissions_report')
def total_commissions_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    first_shift = shifts.first()
    now = datetime.now()

    # ---------- DEFAULT FILTER VALUES ----------
    from_datetime = None
    to_datetime = None

    # ---------- BASE DATA ----------
    employees = Employee.objects.filter(branch=user_branch)

    orders_base = Order.objects.filter(
        branch=user_branch
    ).exclude(status="deleted")

    commissions_base = Commission.objects.filter(
        branch=user_branch
    )

    # ---------- APPLY FILTER ----------
    if request.method == "POST":
        from_datetime = request.POST.get("from_datetime")
        to_datetime = request.POST.get("to_datetime")

        from_dt = parse_arabic_datetime(from_datetime)
        to_dt = parse_arabic_datetime(to_datetime)

        if to_dt is None:
            to_dt = now

        orders_base = orders_base.filter(
            date_created__range=(from_dt, to_dt)
        )

        commissions_base = commissions_base.filter(
            date__range=(from_dt, to_dt)
        )

    # ---------- ORDERS ----------
    orders = orders_base.values("employee").annotate(
        total_invoices=Count("id"),
        total_income=Sum("total_ex_vat")
    )

    invoices_count = orders_base.aggregate(sum=Count("id")).get('sum')
    orders_totals = orders_base.aggregate(sum=Sum("total_ex_vat")).get('sum')

    # ---------- COMMISSIONS ----------
    commissions = commissions_base.values("employee").annotate(
        total_commissions=Sum("commission_amount"),
        total_paid=Sum("paid_amount"),
        total_remaining=Sum("remaining")
    )

    commissions_totals = commissions_base.aggregate(sum=Sum("commission_amount")).get('sum')
    paid_commissions = commissions_base.aggregate(sum=Sum("paid_amount")).get('sum')
    remaining_commissions = commissions_base.aggregate(sum=Sum("remaining")).get('sum')

    context = {
        'employees': employees,
        'orders': orders,
        'commissions': commissions,

        # Flatpickr values
        'from_datetime': from_datetime,
        'to_datetime': to_datetime,

        # Totals
        'orders_totals': orders_totals,
        'invoices_count': invoices_count,
        'commissions_totals': commissions_totals,
        'paid_commissions': paid_commissions,
        'remaining_commissions': remaining_commissions,

        # For UI consistency
        'shifts': shifts,
        'first_shift': first_shift,
        'now': now,
    }

    return render(request, "reports/total_commissions_report.html", context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='total_employee_report')
def employee_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    first_shift = Shift.objects.filter(branch=user_branch).first()
    now = datetime.now()
    employees = Employee.objects.filter(branch=user_branch).exclude(position = "branch manager")
    if request.method == "POST":
        selected_employee = Employee.objects.get(id=request.POST.get('employee'))
        from_shift = Shift.objects.get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.get(id=request.POST.get('to_shift'))
        if to_shift.end_at is None:
            to_shift_end = datetime.now()
        else:
            to_shift_end = to_shift.end_at
        shifts = Shift.objects.filter(branch=user_branch)
        orders = Order.objects.values("shift").filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).annotate(total_invoices=Count("id")).annotate(total_income=Sum("total"))
        commissions = Commission.objects.values("shift").filter(branch=user_branch).filter(employee=selected_employee).filter(date__range=(from_shift.start_at,to_shift_end)).annotate(total_commissions=Sum("commission_amount")).annotate(total_paid=Sum("paid_amount")).annotate(total_remaining=Sum("remaining"))

        employee_join_date = selected_employee.join_date
        now_date = datetime.now().date()

        total_employee_sales = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).aggregate(sum=Sum("total")).get('sum')
        if total_employee_sales is None:
            total_employee_sales = 0
        total_employee_invoices = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).aggregate(sum=Count("total")).get('sum')
        number_of_months = (now_date.year - employee_join_date.year) * 12 + (now_date.month - employee_join_date.month)
        if number_of_months == 0:
            number_of_months = 1
        emp_month_sales_avarage = Decimal(total_employee_sales) / number_of_months
        emp_month_invoices_avarage = Decimal(total_employee_invoices) / number_of_months

        tfoot_total_employee_sales = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Sum("total_ex_vat")).get('sum')
        tfoot_total_employee_invoices = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Count("total")).get('sum')
        tfoot_total_employee_commissions = Commission.objects.filter(branch=user_branch).filter(employee=selected_employee).filter(date__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Sum("commission_amount")).get('sum')
        tfoot_total_paid_commissions = Commission.objects.filter(branch=user_branch).filter(employee=selected_employee).filter(date__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Sum("paid_amount")).get('sum')
        tfoot_total_remaining_commissions = Commission.objects.filter(branch=user_branch).filter(employee=selected_employee).filter(date__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Sum("remaining")).get('sum')

        context={
            'selected_employee': selected_employee,
            'employees': employees,
            'orders': orders,
            'commissions': commissions,
            'shifts':shifts,
            'selected_from_shift': from_shift,
            'selected_to_shift': to_shift,
            'first_shift': first_shift,
            'to_shift_end': to_shift_end,
            'emp_month_sales_avarage': emp_month_sales_avarage,
            'emp_month_invoices_avarage': emp_month_invoices_avarage,
            'tfoot_total_employee_sales': tfoot_total_employee_sales,
            'tfoot_total_employee_invoices': tfoot_total_employee_invoices,
            'tfoot_total_employee_commissions': tfoot_total_employee_commissions,
            'tfoot_total_paid_commissions': tfoot_total_paid_commissions,
            'tfoot_total_remaining_commissions': tfoot_total_remaining_commissions,
        }
        return render(request,"reports/employee_report.html",context)
    context={
        'shifts':shifts,
        'first_shift': first_shift,
        'now': now,
        'employees': employees,
    }
    return render(request,"reports/employee_report.html",context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='detailed_employee_report')
def detailed_employee_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    first_shift = Shift.objects.filter(branch=user_branch).first()
    now = datetime.now()
    employees = Employee.objects.filter(branch=user_branch).exclude(position = "branch manager")
    if request.method == "POST":
        selected_employee = Employee.objects.get(id=request.POST.get('employee'))
        from_shift = Shift.objects.get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.get(id=request.POST.get('to_shift'))
        if to_shift.end_at is None:
            to_shift_end = datetime.now()
        else:
            to_shift_end = to_shift.end_at
        shifts = Shift.objects.filter(branch=user_branch)
        orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end))

        employee_join_date = selected_employee.join_date.date()
        now_date = datetime.now().date()

        total_employee_sales = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).aggregate(sum=Sum("total")).get('sum')
        if total_employee_sales is None:
            total_employee_sales = 0
        total_employee_invoices = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).aggregate(sum=Count("total")).get('sum')

        number_of_months = (now_date.year - employee_join_date.year) * 12 + (now_date.month - employee_join_date.month)
        if number_of_months == 0:
            number_of_months = 1
        emp_month_sales_avarage = Decimal(total_employee_sales) / number_of_months
        emp_month_invoices_avarage = Decimal(total_employee_invoices) / number_of_months

        delta_days = now_date - employee_join_date
        number_of_days = delta_days.days
        if number_of_days < 1:
            number_of_days = 1
        emp_day_sales_avarage = Decimal(total_employee_sales) / number_of_days
        emp_day_invoices_avarage = Decimal(total_employee_invoices) / number_of_days

        best_selling_service = Service.objects.filter(orderservice__employee=selected_employee).annotate(quantity_sum=Sum('orderservice__quantity')).order_by('-quantity_sum')[:1]
        less_selling_service = Service.objects.filter(orderservice__employee=selected_employee).annotate(quantity_sum=Sum('orderservice__quantity')).order_by('quantity_sum')[:1]
        all_services = Service.objects.filter(branch=user_branch)
        all_sold_services = Service.objects.filter(orderservice__employee=selected_employee)
        not_sold_services=[]

        for service in all_services:
            if service not in all_sold_services:
                not_sold_services.append(service.name)


        total_cash = Order.objects.filter(branch=request.session['branch_id']).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).filter(payment_method = "cash").aggregate(sum = Sum('total')).get('sum')
        total_credit = Order.objects.filter(branch=request.session['branch_id']).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).filter(payment_method = "online").aggregate(sum = Sum('total')).get('sum')

        tfoot_total_employee_sales = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Sum("total")).get('sum')
        tfoot_total_employee_invoices = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(employee=selected_employee).filter(date_created__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Count("total")).get('sum')
        tfoot_total_employee_commissions = Commission.objects.filter(branch=user_branch).filter(employee=selected_employee).filter(date__range=(from_shift.start_at,to_shift_end)).aggregate(sum=Sum("commission_amount")).get('sum')

        context={
            'selected_employee': selected_employee,
            'employees': employees,
            'orders': orders,
            'commissions': commissions,
            'shifts':shifts,
            'selected_from_shift': from_shift,
            'selected_to_shift': to_shift,
            'first_shift': first_shift,
            'to_shift_end': to_shift_end,
            'emp_month_sales_avarage': emp_month_sales_avarage,
            'emp_month_invoices_avarage': emp_month_invoices_avarage,
            'emp_day_sales_avarage': emp_day_sales_avarage,
            'emp_day_invoices_avarage': emp_day_invoices_avarage,
            'best_selling_service': best_selling_service,
            'less_selling_service': less_selling_service,
            'not_sold_services': not_sold_services,
            'tfoot_total_employee_sales': tfoot_total_employee_sales,
            'tfoot_total_employee_invoices': tfoot_total_employee_invoices,
            'tfoot_total_employee_commissions': tfoot_total_employee_commissions,
            'total_cash': total_cash,
            'total_credit': total_credit,
        }
        return render(request,"reports/detailed_employee_report.html",context)
    context={
        'shifts':shifts,
        'first_shift': first_shift,
        'now': now,
        'employees': employees,
    }
    return render(request,"reports/detailed_employee_report.html",context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='sales_tax_report')
def sales_tax_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shift_years = Shift.objects.filter(branch=user_branch).dates('start_at','year',order='DESC')
    if request.method == "POST":
        selected_year = request.POST.get('year')
        selected_quarter = request.POST.get('quarter')

        if selected_quarter == "1":
            orders=Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=[selected_year+"-01-01",selected_year+"-03-31"])

        if selected_quarter == "2":
            orders=Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=[selected_year+"-04-01",selected_year+"-06-30"])

        if selected_quarter == "3":
            orders=Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=[selected_year+"-07-01",selected_year+"-09-30"])

        if selected_quarter == "4":
            orders=Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=[selected_year+"-10-01",selected_year+"-12-31"])

        total_vat_amount = orders.aggregate(sum=Sum('vat_amount')).get('sum')
        total_amount = orders.aggregate(sum=Sum('total')).get('sum')

        context={
            'selected_year':selected_year,
            'selected_quarter':selected_quarter,
            'shift_years': shift_years,
            'orders':orders,
            'total_vat_amount':total_vat_amount,
            'total_amount':total_amount,
        }
        return render(request,'reports/sales_tax_report.html',context)

    context={
        'shift_years': shift_years
    }
    return render(request,'reports/sales_tax_report.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='purchases_tax_report')
def purchases_tax_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shift_years = Shift.objects.filter(branch=user_branch).dates('start_at','year',order='DESC')
    if request.method == "POST":
        selected_year = request.POST.get('year')
        selected_quarter = request.POST.get('quarter')

        if selected_quarter == "1":
            purchases=Purchase.objects.filter(branch=user_branch).filter(date_created__range=[selected_year+"-01-01",selected_year+"-03-31"])

        if selected_quarter == "2":
            purchases=Purchase.objects.filter(branch=user_branch).filter(date_created__range=[selected_year+"-04-01",selected_year+"-06-30"])

        if selected_quarter == "3":
            purchases=Purchase.objects.filter(branch=user_branch).filter(date_created__range=[selected_year+"-07-01",selected_year+"-09-30"])

        if selected_quarter == "4":
            purchases=Purchase.objects.filter(branch=user_branch).filter(date_created__range=[selected_year+"-10-01",selected_year+"-12-31"])

        total_vat_amount = purchases.aggregate(sum=Sum('vat_amount')).get('sum')
        total_amount = purchases.aggregate(sum=Sum('total')).get('sum')

        context={
            'selected_year':selected_year,
            'selected_quarter':selected_quarter,
            'shift_years': shift_years,
            'purchases':purchases,
            'total_vat_amount':total_vat_amount,
            'total_amount':total_amount,
        }
        return render(request,'reports/purchases_tax_report.html',context)

    context={
        'shift_years': shift_years
    }
    return render(request,'reports/purchases_tax_report.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='deductions')
def deductions(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    deductions_qs = Deduction.objects.filter(
        branch=user_branch
    ).order_by('-id')

    paginator = Paginator(deductions_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'deductions': page_obj.object_list,
    }
    return render(request, 'deductions/index.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='deductions')
def create_deduction(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employees = Employee.objects.filter(branch=user_branch)

    if request.method == "POST":
        employee = Employee.objects.get(id=request.POST.get('employee'))
        amount = request.POST.get('amount')
        reason = request.POST.get('reason')
        deduction = Deduction()
        deduction.employee = employee
        deduction.amount = amount
        deduction.reason = reason
        deduction.branch = user_branch
        deduction.save()
#-------------------------------------------------------------- add deduction to employee credit -------------------------------------------------------
        employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
        if employee_final_credit is not None:
            start_credit_amount = employee_final_credit.final_credit
        else:
            start_credit_amount = 0.00
        employee_credit = EmployeeCredit()
        employee_credit.date = datetime.now().replace(microsecond=0)
        employee_credit.current_credit = start_credit_amount
        employee_credit.item = reason
        employee_credit.creditor = 0
        employee_credit.debitor = amount
        employee_credit.final_credit = Decimal(start_credit_amount) - Decimal(amount)
        employee_credit.branch = user_branch
        employee_credit.employee = employee
        employee_credit.deduction = deduction
        employee_credit.save()

#-------------------------------------------------------------------------------------------------------------------------------------------------------
        messages.success(request, deduction.id)
        # messages.success(request, _("deduction added successfully"))
        return redirect("deductions")

    context={
        'employees':employees
    }
    return render(request,'deductions/create.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='deductions')
def update_deduction(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    deduction = Deduction.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, deduction)
    if deny: return deny
    employees = Employee.objects.filter(branch=user_branch)
    if request.method == "POST":
        employee = Employee.objects.get(id=request.POST.get('employee'))
        amount = request.POST.get('amount')
        reason = request.POST.get('reason')
        deduction.employee = employee
        deduction.amount = amount
        deduction.reason = reason
        deduction.save()
        messages.success(request, _("deduction updated successfully"))
        return redirect("deductions")

    context={
        'deduction': deduction,
        'employees': employees,
    }
    return render(request,'deductions/update.html',context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='deductions')
def delete_deduction(request,pk):
    deduction = Deduction.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, deduction)
    if deny: return deny
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    if request.method == "POST":
#---------------------------------------------------------------------delete deduction from employee credit-----------------------------------------
        employee_credit_to_delete = EmployeeCredit.objects.get(deduction=deduction)
        employee_credit_before_record = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=deduction.employee).filter(date__lt=employee_credit_to_delete.date).order_by('-date').first()
        if employee_credit_before_record is not None:
            new_final_credit = employee_credit_before_record.final_credit
        else:
            new_final_credit = 0
        employee_credits_to_update = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=deduction.employee).filter(date__gt=employee_credit_to_delete.date)
        if employee_credits_to_update is not None:
            for credit in employee_credits_to_update:
                credit.current_credit = new_final_credit
                if credit.item == "commission":
                    credit.final_credit = Decimal(new_final_credit) + Decimal(credit.creditor)
                if credit.deduction is not None:
                    credit.final_credit = Decimal(new_final_credit) - Decimal(credit.debitor)

                if credit.advance is not None:
                    credit.final_credit = Decimal(new_final_credit) - Decimal(credit.debitor)
                credit.save()
                new_final_credit = credit.final_credit
        employee_credit_to_delete.delete()
#---------------------------------------------------------------------------------------------------------------------------------------------------
        deduction.delete()
        # messages.success(request, _("deduction deleted successfully"))
        return redirect("deductions")

    context = {
        'deduction' : deduction
    }
    return render(request, 'deductions/delete_confirm.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='advances')
def advances(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    advances_qs = Advance.objects.filter(
        branch=user_branch
    ).order_by('-id')

    paginator = Paginator(advances_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'advances': page_obj.object_list,
    }
    return render(request, 'advances/index.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='advances')
def create_advance(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employees = Employee.objects.filter(branch=user_branch)

    if request.method == "POST":
        employee = Employee.objects.get(id=request.POST.get('employee'))
        amount = request.POST.get('amount')
        statement = request.POST.get('statement')
        advance = Advance()
        advance.employee = employee
        advance.amount = amount
        advance.statement = statement
        advance.branch = user_branch
        advance.save()
#-------------------------------------------------------------- add advance to employee credit -------------------------------------------------------
        employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
        if employee_final_credit is not None:
            start_credit_amount = employee_final_credit.final_credit
        else:
            start_credit_amount = 0.00
        employee_credit = EmployeeCredit()
        employee_credit.date = datetime.now().replace(microsecond=0)
        employee_credit.current_credit = start_credit_amount
        employee_credit.item = statement
        employee_credit.creditor = 0
        employee_credit.debitor = amount
        employee_credit.final_credit = Decimal(start_credit_amount) - Decimal(amount)
        employee_credit.branch = user_branch
        employee_credit.employee = employee
        employee_credit.advance = advance
        employee_credit.save()

#-------------------------------------------------------------------------------------------------------------------------------------------------------
        # messages.success(request, _("advance added successfully"))
        messages.success(request, advance.id)
        return redirect("advances")

    context={
        'employees':employees
    }
    return render(request,'advances/create.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='advances')
def update_advance(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    advance = Advance.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, advance)
    if deny: return deny
    employees = Employee.objects.filter(branch=user_branch)
    if request.method == "POST":
        employee = Employee.objects.get(id=request.POST.get('employee'))
        amount = request.POST.get('amount')
        statement = request.POST.get('statement')
        advance.employee = employee
        advance.amount = amount
        advance.statement = statement
        advance.save()
        messages.success(request, _("advance updated successfully"))
        return redirect("advances")

    context={
        'advance': advance,
        'employees': employees,
    }
    return render(request,'advances/update.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='advances')
def delete_advance(request,pk):
    advance = Advance.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, advance)
    if deny: return deny
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    if request.method == "POST":
#---------------------------------------------------------------------delete advance from employee credit-----------------------------------------
        employee_credit_to_delete = EmployeeCredit.objects.get(advance=advance)
        employee_credit_before_record = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=advance.employee).filter(date__lt=employee_credit_to_delete.date).order_by('-date').first()
        if employee_credit_before_record is not None:
            new_final_credit = employee_credit_before_record.final_credit
        else:
            new_final_credit = 0
        employee_credits_to_update = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=advance.employee).filter(date__gt=employee_credit_to_delete.date)
        if employee_credits_to_update is not None:
            for credit in employee_credits_to_update:
                credit.current_credit = new_final_credit
                if credit.item == "commission":
                    credit.final_credit = Decimal(new_final_credit) + Decimal(credit.creditor)
                if credit.deduction is not None:
                    credit.final_credit = Decimal(new_final_credit) - Decimal(credit.debitor)
                if credit.advance is not None:
                    credit.final_credit = Decimal(new_final_credit) - Decimal(credit.debitor)
                credit.save()
                new_final_credit = credit.final_credit
        employee_credit_to_delete.delete()
#---------------------------------------------------------------------------------------------------------------------------------------------------
        advance.delete()
        # messages.success(request, _("advance deleted successfully"))
        return redirect("advances")

    context = {
        'advance' : advance
    }
    return render(request, 'advances/delete_confirm.html', context)


@login_required(login_url='/members/login_user')
@transaction.atomic
def reopen_last_shift(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employees = Employee.objects.filter(branch=user_branch)
    shift = Shift.objects.filter(branch=user_branch).last()
    if shift:
        reckoning_after_shift = Reckoning.objects.filter(branch=user_branch).filter(date__gt=shift.end_at)
        if reckoning_after_shift:
            messages.error(request, _("you cannot re-open the last shift because you've already make reckoning for the shift"))
            return redirect("index")

        cashier_feed_after_shift = CashierFeed.objects.filter(branch=user_branch).filter(date_created__gt=shift.end_at)
        if cashier_feed_after_shift:
            messages.error(request, _("you cannot re-open the last shift, please delete cashier feed first"))
            return redirect("index")

        cashier_deduct_after_shift = CashierDeduct.objects.filter(branch=user_branch).filter(date_created__gt=shift.end_at)
        if cashier_deduct_after_shift:
            messages.error(request, _("you cannot re-open the last shift, please delete cashier deduct first"))
            return redirect("index")

        shift.end_at = None
        shift.save()
        cashier_cash_progress = CashierCashProgress.objects.filter(branch=user_branch).filter(shift=shift).last()
        if cashier_cash_progress:

            cashier_final = cashier_cash_progress.current_cash_amount
            cashier_cash_progresses_to_update = CashierCashProgress.objects.filter(branch=user_branch).filter(date__gt=cashier_cash_progress.date)

            if cashier_cash_progresses_to_update:
                for cashier_cash in cashier_cash_progresses_to_update:
                    previous_cash = cashier_cash.start_cash_amount
                    cashier_cash.start_cash_amount = cashier_final
                    cashier_cash.current_cash_amount = Decimal(cashier_cash.current_cash_amount) - Decimal(previous_cash) + Decimal(cashier_cash.start_cash_amount)
                    cashier_cash.save()
                    cashier_final = cashier_cash.current_cash_amount

            cashier_cash_progress.delete()

        days_report = DaysReport.objects.filter(branch=user_branch).last()
        days_report.delete()

        branch_credit_progress = BranchCreditProgress.objects.filter(branch=user_branch).filter(shift=shift).last()


        branch_final_credit = branch_credit_progress.final_credit
        branch_credits_after = BranchCreditProgress.objects.filter(branch=user_branch).filter(date__gt=branch_credit_progress.date)

        if branch_credits_after is not None:
            for credit_after in branch_credits_after:
                credit_after.start_credit_amount = branch_final_credit
                credit_after.credit = Decimal(credit_after.cash_payment_total) - Decimal(credit_after.total_paid_commissions) - Decimal(credit_after.total_remaining_commissions) - Decimal(credit_after.total_purchases_amount) - Decimal(credit_after.total_incidental_purchases_amount)
                credit_after.final_credit = Decimal(credit_after.start_credit_amount) + Decimal(credit_after.credit)
                credit_after.save()
                branch_final_credit = credit_after.final_credit


        branch_credit_progress.delete()



        # employee_credits = EmployeeCredit.objects.filter(branch=user_branch).filter(shift=shift)
        # for emp_credit in employee_credits:
        #     emp_credit.delete()




#---------------------------------------------------------------------delete shift record from employee credit-----------------------------------------
        for employee in employees:
            employee_credit_to_delete = EmployeeCredit.objects.filter(branch=user_branch).filter(deduction=None,advance=None).filter(shift=shift).get(employee=employee)
            employee_credit_before_record = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).filter(date__lt=employee_credit_to_delete.date).order_by('-date').first()
            if employee_credit_before_record is not None:
                new_final_credit = employee_credit_before_record.final_credit
            else:
                new_final_credit = 0
            employee_credits_to_update = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).filter(date__gt=employee_credit_to_delete.date)
            if employee_credits_to_update is not None:
                for credit in employee_credits_to_update:
                    credit.current_credit = new_final_credit
                    if credit.item == "commission":
                        credit.final_credit = Decimal(new_final_credit) + Decimal(credit.creditor)
                    if credit.deduction is not None:
                        credit.final_credit = Decimal(new_final_credit) - Decimal(credit.debitor)

                    if credit.advance is not None:
                        credit.final_credit = Decimal(new_final_credit) - Decimal(credit.debitor)
                    credit.save()
                    new_final_credit = credit.final_credit
            employee_credit_to_delete.delete()

        last_cashier_cash_progress = CashierCashProgress.objects.filter(branch=user_branch).order_by('-date').first()

        if last_cashier_cash_progress is None:
            current_cash_amount = 0
        else:
            current_cash_amount = last_cashier_cash_progress.current_cash_amount

        if request.user.groups.filter(name="cashier").exists():
            user = request.user
            user.cashier_cash = current_cash_amount
            user.save()
        else:
            cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=user_branch.id).filter(groups__name__in=['cashier']).first()
            cashier.cashier_cash = current_cash_amount
            cashier.save()

        messages.success(request, _("last shift re-opened successfully"))
        return redirect("index")
    else:
        messages.success(request, _("there is no shift to re-open"))
        return redirect("index")



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='employee_credit')
def employee_credits(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-start_at')
    employees = Employee.objects.filter(branch=user_branch)

    # ---------- CLEAR FILTERS ONLY ON FRESH GET ----------
    if request.method == "GET" and not request.GET.get('page'):
        request.session.pop('from_datetime', None)
        request.session.pop('to_datetime', None)
        request.session.pop('employee_id', None)

    # ---------- SAVE FILTERS ON POST ----------
    if request.method == "POST":
        request.session['from_datetime'] = request.POST.get("from_datetime")
        request.session['to_datetime'] = request.POST.get("to_datetime")
        request.session['employee_id'] = request.POST.get("employee")

    from_datetime = request.session.get('from_datetime')
    to_datetime = request.session.get('to_datetime')
    employee_id = request.session.get('employee_id')
    selected_employee = Employee.objects.get(id=employee_id) if employee_id else None

    # ---------- BASE QUERYSET ----------
    credits_qs = EmployeeCredit.objects.filter(branch=user_branch)

    # ---------- APPLY FILTERS OR SHOW ALL ----------
    if from_datetime and to_datetime and selected_employee:
        from_dt = parse_arabic_datetime(from_datetime)
        to_dt = parse_arabic_datetime(to_datetime)

        credits_qs = credits_qs.filter(
            employee=selected_employee,
            date__range=[from_dt, to_dt]
        ).order_by('-date')
    else:
        credits_qs = credits_qs.order_by('-date')

    # ---------- PAGINATION ----------
    paginator = Paginator(credits_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # ---------- SALARY & COMMISSION CALCULATION ----------
    calculated_salary = 0
    number_of_work_days = 0
    remaining_commissions = 0

    if selected_employee:
        if selected_employee.deal_type in ["only salary", "salary and commission"]:
            d = datetime.today()
            last_date_of_month = date(d.year, d.month, calendar.monthrange(d.year, d.month)[-1])
            today_date = d.date()
            if last_date_of_month != today_date:
                first_date_of_month = datetime.today().replace(day=1).date()
                number_of_work_days = abs((today_date - first_date_of_month).days)
                salary_per_day = Decimal(selected_employee.salary) / 30
                calculated_salary = salary_per_day * number_of_work_days

        if selected_employee.deal_type in ["only commission", "salary and commission"]:
            remaining_commissions = Commission.objects.filter(
                branch=user_branch,
                employee=selected_employee
            ).aggregate(sum=Sum('remaining')).get('sum') or 0

    # ---------- CONTEXT ----------
    context = {
        'shifts': shifts,
        'employees': employees,
        'selected_employee': selected_employee,
        'from_datetime': from_datetime,
        'to_datetime': to_datetime,

        # Pagination
        'page_obj': page_obj,
        'employee_credits': page_obj.object_list,

        # Salary & commissions
        'number_of_work_days': number_of_work_days,
        'calculated_salary': calculated_salary,
        'remaining_commissions': remaining_commissions,
    }

    return render(request, 'reports/employee_credits_report.html', context)


    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    # context = {
    #     'shifts': shifts,
    #     'employees': employees,
    # }
    # return render(request, 'reports/employee_credits_report.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def reckoning(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).exclude(end_at__isnull=True).order_by('-id')
    employees_id_list = Commission.objects.filter(branch=user_branch).values_list('employee_id').distinct()
    # target_emp_id_list = TargetCommission.objects.filter(branch=user_branch).values_list('employee_id').distinct()
    employees = Employee.objects.filter(branch=user_branch).filter(id__in=employees_id_list)
    # target_employees = Employee.objects.filter(branch=user_branch).filter(id__in=target_emp_id_list)
    last_branch_credit_progress = BranchCreditProgress.objects.filter(branch=user_branch).order_by('-date').first()
    if last_branch_credit_progress is not None:
        last_branch_credit = Decimal(last_branch_credit_progress.final_credit)
    else:
        last_branch_credit = 0
    if request.method == "POST":
        from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to_shift'))
        if to_shift.end_at is None:
            to_shift_date = datetime.now()
        else:
            to_shift_date = to_shift.end_at
        last_branch_credit_progress = BranchCreditProgress.objects.filter(branch=user_branch).filter(shift=to_shift).last()
        if last_branch_credit_progress is not None:
            last_branch_credit = Decimal(last_branch_credit_progress.final_credit)
        else:
            last_branch_credit = 0
        commissions = Commission.objects.values("employee").filter(branch=user_branch).filter(date__range=(from_shift.start_at,to_shift_date)).annotate(total_remaining=Sum("remaining"))

        total_advances = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(Q(advance__isnull=False)).annotate(total=Sum("debitor"))
        total_took_advances = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(item="take advance").annotate(total=Sum("advances_and_deductions"))

        total_deductions = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(Q(deduction__isnull=False)).annotate(total=Sum("debitor"))
        total_took_deductions = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(item="take deduction").annotate(total=Sum("advances_and_deductions"))
        # target_commissions = TargetCommission.objects.values("employee").filter(branch=user_branch).filter(date__range=[from_shift.start_at,to_shift.end_at]).annotate(total_remaining=Sum("remaining"))
        context = {
            'commissions': commissions,
            # 'target_commissions': target_commissions,
            'employees': employees,
            # 'target_employees': target_employees,
            'last_branch_credit': last_branch_credit,
            'shifts':shifts,
            'from_shift':from_shift,
            'to_shift':to_shift,
            'total_advances':total_advances,
            'total_took_advances':total_took_advances,

            'total_deductions':total_deductions,
            'total_took_deductions':total_took_deductions,
        }
        return render(request,'reckoning.html',context)
    first_shift = Shift.objects.filter(branch=user_branch).first()
    last_shift = Shift.objects.filter(branch=user_branch).exclude(end_at__isnull=True).last()
    if last_shift.end_at is None:
        last_shift_final = Shift.objects.filter(branch=user_branch).filter(id__lt = last_shift.id).last()
    else:
        last_shift_final = last_shift
    commissions = Commission.objects.values("employee").filter(branch=user_branch).filter(date__range=[first_shift.start_at,last_shift_final.end_at]).annotate(total_remaining=Sum("remaining"))

    total_advances = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(Q(advance__isnull=False)).annotate(total=Sum("debitor"))
    total_took_advances = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(item="take advance").annotate(total=Sum("advances_and_deductions"))

    total_deductions = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(Q(deduction__isnull=False)).annotate(total=Sum("debitor"))
    total_took_deductions = EmployeeCredit.objects.filter(branch=user_branch).values("employee").filter(item="take deduction").annotate(total=Sum("advances_and_deductions"))
    # target_commissions = TargetCommission.objects.values("employee").filter(branch=user_branch).filter(date__range=[first_shift.start_at,last_shift_final.end_at]).annotate(total_remaining=Sum("remaining"))
    context = {
        'commissions': commissions,
        # 'target_commissions': target_commissions,
        'employees': employees,
        # 'target_employees': target_employees,
        'last_branch_credit': last_branch_credit,
        'shifts':shifts,
        'total_advances':total_advances,
        'total_took_advances':total_took_advances,

        'total_deductions':total_deductions,
        'total_took_deductions':total_took_deductions,
    }
    return render(request,'reckoning.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
@transaction.atomic
def create_reckoning(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    if request.method == "POST":
        employees = request.POST.getlist('employees[]')
        dues = request.POST.getlist('dues[]')
        # target_dues = request.POST.getlist('target_dues[]')
        deductions = request.POST.getlist('deductions[]')
        # target_deductions = request.POST.getlist('target_deductions[]')
        statements = request.POST.getlist('statements[]')
        # target_statements = request.POST.getlist('target_statements[]')
        cashier_amount_result = Decimal(request.POST.get('cashier_amount_result'))
        # target_totals = request.POST.getlist('target_totals[]')
        if request.POST.get('from'):
            from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from'))
        else:
            from_shift = Shift.objects.filter(branch=user_branch).first()
        if request.POST.get('to'):
            to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to'))
            if to_shift.end_at is None:
                to_shift = datetime.now().replace(microsecond=0)
            else:
                to_shift = to_shift.end_at
        else:
            to_shift = Shift.objects.filter(branch=user_branch).last()
            if to_shift.end_at is None:
                to_shift = datetime.now().replace(microsecond=0)
            else:
                to_shift = to_shift.end_at

        # amounts_to_pay = request.POST.getlist('amounts_to_pay[]')
        # remainings = request.POST.getlist('remainings[]')
#--------------------------------------------------------------update cashier cash progress table----------------------------------------------------------
        branch_credit_progress = BranchCreditProgress()
        cashier_cash_progress = CashierCashProgress()
        last_credit_progress = BranchCreditProgress.objects.filter(branch=user_branch).filter(date__lte=to_shift).order_by('-date').first()
        total_deductions = 0
        # cashier = CustomUser.objects.filter(groups__name="cashier").filter(branch = user_branch).first()
        for deduction in deductions:
            if len(deduction) > 0:
                total_deductions+=Decimal(deduction)

        if last_credit_progress is not None:
            last_branch_final_credit = Decimal(last_credit_progress.final_credit)
        else:
            last_branch_final_credit = 0

        if last_branch_final_credit < 0:
            cashier_cash = CashierCashProgress.objects.filter(branch=user_branch).filter(date__lte=to_shift).order_by('-date').first()
            if cashier_cash is not None:
                last_cashier_final_cash = Decimal(cashier_cash.current_cash_amount)
            else:
                last_cashier_final_cash = 0
            # total_deposit = Decimal(last_credit_progress.final_credit) + total_deductions + last_cashier_final_cash
            # total_deposit = Decimal(last_credit_progress.final_credit) + total_deductions
            # total_deposit = abs(total_deposit)
            if cashier_amount_result < 0:
                cashier_cash_progress.start_cash_amount = last_cashier_final_cash
                cashier_cash_progress.income_amount = 0
                cashier_cash_progress.feed_amount = abs(cashier_amount_result)
                cashier_cash_progress.paid_commissions_amount = 0
                # cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + abs(total_deposit)
                cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + abs(cashier_amount_result)
                cashier_cash_progress.date = to_shift + timedelta(seconds=5)
                cashier_cash_progress.branch = user_branch
                cashier_cash_progress.Incidental_purchases_amount = 0
                cashier_cash_progress.purchases_amount = 0
                cashier_cash_progress.save()

            else:
                cashier_cash_progress.start_cash_amount = last_cashier_final_cash
                cashier_cash_progress.income_amount = 0
                cashier_cash_progress.feed_amount = -cashier_amount_result
                cashier_cash_progress.paid_commissions_amount = 0
                cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + abs(cashier_amount_result)
                cashier_cash_progress.date = to_shift + timedelta(seconds=5)
                cashier_cash_progress.branch = user_branch
                cashier_cash_progress.Incidental_purchases_amount = 0
                cashier_cash_progress.purchases_amount = 0
                cashier_cash_progress.save()

        else:
            cashier_cash = CashierCashProgress.objects.filter(branch=user_branch).filter(date__lte=to_shift).order_by('-date').first()
            if cashier_cash is not None:
                last_cashier_final_cash = Decimal(cashier_cash.current_cash_amount)
            else:
                last_cashier_final_cash = 0
            # total_deposit = Decimal(last_credit_progress.final_credit) + total_deductions
            # total_deposit = abs(total_deposit)
            if cashier_amount_result < 0:
                cashier_cash_progress.start_cash_amount = last_cashier_final_cash
                cashier_cash_progress.income_amount = 0
                cashier_cash_progress.feed_amount = abs(cashier_amount_result)
                cashier_cash_progress.paid_commissions_amount = 0
                cashier_cash_progress.current_cash_amount = last_cashier_final_cash - cashier_amount_result
                cashier_cash_progress.date = to_shift + timedelta(seconds=5)
                cashier_cash_progress.branch = user_branch
                cashier_cash_progress.Incidental_purchases_amount = 0
                cashier_cash_progress.purchases_amount = 0
                cashier_cash_progress.save()

            else:
                cashier_cash_progress.start_cash_amount = last_cashier_final_cash
                cashier_cash_progress.income_amount = 0
                cashier_cash_progress.feed_amount = cashier_amount_result
                cashier_cash_progress.paid_commissions_amount = 0
                cashier_cash_progress.current_cash_amount = last_cashier_final_cash - cashier_amount_result
                cashier_cash_progress.date = to_shift + timedelta(seconds=5)
                cashier_cash_progress.branch = user_branch
                cashier_cash_progress.Incidental_purchases_amount = 0
                cashier_cash_progress.purchases_amount = 0
                cashier_cash_progress.save()

        cashier_final_credit = cashier_cash_progress.current_cash_amount
        cashier_cash_after = CashierCashProgress.objects.filter(branch=user_branch).filter(date__gt=cashier_cash_progress.date)

        if cashier_cash_after is not None:
            for cash_after in cashier_cash_after:
                previous_cash = cash_after.start_cash_amount
                cash_after.start_cash_amount = cashier_final_credit
                cash_after.current_cash_amount = Decimal(cash_after.current_cash_amount) - Decimal(previous_cash) + Decimal(cash_after.start_cash_amount)
                cash_after.save()
                cashier_final_credit = cash_after.current_cash_amount

#--------------------------------------------------------------update branch credit progress table----------------------------------------------------------


        if last_credit_progress is not None:
            initial_credit = last_credit_progress.final_credit
        else:
            initial_credit = 0

        if initial_credit >= 0:
            branch_credit_progress.date = to_shift + timedelta(seconds=5)
            branch_credit_progress.start_credit_amount = initial_credit
            branch_credit_progress.cash_payment_total = 0
            branch_credit_progress.credit_payment_total = 0
            branch_credit_progress.total_income = 0
            branch_credit_progress.total_commissions = 0
            branch_credit_progress.total_paid_commissions = 0
            branch_credit_progress.total_remaining_commissions = 0
            branch_credit_progress.total_purchases_amount = 0
            branch_credit_progress.total_incidental_purchases_amount = 0
            branch_credit_progress.credit = 0
            branch_credit_progress.total_deductions = total_deductions
            branch_credit_progress.total_cash_feed = abs(cashier_amount_result)
            branch_credit_progress.final_credit = abs(cashier_amount_result) - Decimal(total_deductions) - Decimal(initial_credit)
            branch_credit_progress.branch = user_branch
            branch_credit_progress.save()

        if initial_credit < 0:
            branch_credit_progress.date = to_shift + timedelta(seconds=5)
            branch_credit_progress.start_credit_amount = initial_credit
            branch_credit_progress.cash_payment_total = 0
            branch_credit_progress.credit_payment_total = 0
            branch_credit_progress.total_income = 0
            branch_credit_progress.total_commissions = 0
            branch_credit_progress.total_paid_commissions = 0
            branch_credit_progress.total_remaining_commissions = 0
            branch_credit_progress.total_purchases_amount = 0
            branch_credit_progress.total_incidental_purchases_amount = 0
            branch_credit_progress.credit = 0
            branch_credit_progress.total_deductions = total_deductions
            branch_credit_progress.total_cash_feed = abs(cashier_amount_result)
            branch_credit_progress.final_credit = Decimal(initial_credit) + Decimal(total_deductions) + abs(cashier_amount_result)
            branch_credit_progress.branch = user_branch
            branch_credit_progress.save()

        branch_final_credit = branch_credit_progress.final_credit
        branch_credits_after = BranchCreditProgress.objects.filter(branch=user_branch).filter(date__gt=branch_credit_progress.date)

        if branch_credits_after is not None:
            for credit_after in branch_credits_after:
                credit_after.start_credit_amount = branch_final_credit
                credit_after.credit = Decimal(credit_after.cash_payment_total) - Decimal(credit_after.total_paid_commissions) - Decimal(credit_after.total_remaining_commissions) - Decimal(credit_after.total_purchases_amount) - Decimal(credit_after.total_incidental_purchases_amount)
                credit_after.final_credit = Decimal(credit_after.start_credit_amount) + Decimal(credit_after.credit)
                credit_after.save()
                branch_final_credit = credit_after.final_credit





#-------------------------------------------------------------update main commission table-------------------------------------------------------
        total_dues = 0
        for due in dues:
            total_dues+=Decimal(due)

        total_deductions = 0
        for deduction in deductions:
            if deduction is None or deduction == '':
                deduction=0
            total_deductions+=Decimal(deduction)

        total_remainings = total_dues - total_deductions
        reckoning = Reckoning()
        reckoning.total_dues = total_dues
        reckoning.total_deductions = total_deductions
        reckoning.total_remainings = total_remainings
        # reckoning.date_from = datetime.strptime(str(from_shift.start_at), "%Y-%m-%d %H:%M:%S")
        reckoning.date_from = from_shift.start_at
        # reckoning.date_to = datetime.strptime(str(to_shift), "%Y-%m-%d %H:%M:%S")
        reckoning.date_to = to_shift
        # reckoning.date_from = from_shift.start_at.strptime(str(from_shift.start_at),"YYYY-MM-DD HH:MM[:ss[.uuuuuu]][TZ]")
        # reckoning.date_to = to_shift.strptime(str(to_shift),"YYYY-MM-DD HH:MM[:ss[.uuuuuu]][TZ]")
        reckoning.branch = user_branch
        reckoning.cashier_amount_result = Decimal(cashier_amount_result)
        reckoning.cashier_cash_progress=cashier_cash_progress
        reckoning.branch_credit_progress=branch_credit_progress
        reckoning.save()

        index=0
        for employee in employees:

            current_employee = Employee.objects.get(id=employee)
            commissions = Commission.objects.filter(branch=user_branch).filter(employee=current_employee).filter(date__range=(from_shift.start_at,to_shift)).filter(remaining__gt=0)
            if deductions:
                if len(deductions[index])>0:
                    deduction_amount = Decimal(deductions[index])
                else:
                    deduction_amount = 0

                for commission in commissions:

                    # if deduction_amount > 0:
                    if deduction_amount > Decimal(commission.remaining):
                        deduction_amount-=Decimal(commission.remaining)
                        reckoning_detail = ReckoningDetail()
                        reckoning_detail.reckoning = reckoning
                        reckoning_detail.employee = current_employee
                        reckoning_detail.commission = commission
                        reckoning_detail.remaining_dues = commission.remaining
                        reckoning_detail.deducted_amount = Decimal(commission.remaining)
                        reckoning_detail.statement = statements[index]
                        reckoning_detail.save()

                        commission.paid_amount = Decimal(commission.paid_amount) + Decimal(commission.remaining)
                        commission.remaining = 0


                    else:
                        reckoning_detail = ReckoningDetail()
                        reckoning_detail.reckoning = reckoning
                        reckoning_detail.employee = current_employee
                        reckoning_detail.commission = commission
                        reckoning_detail.remaining_dues = commission.remaining
                        reckoning_detail.deducted_amount = deduction_amount
                        reckoning_detail.statement = statements[index]
                        reckoning_detail.save()
                        commission.remaining-=deduction_amount
                        commission.paid_amount = Decimal(commission.paid_amount) + deduction_amount
                        deduction_amount=0
                    commission.save()

                index+=1
#--------------------------------------------------------------update employee credit table----------------------------------------------------------
        print("deductions list is: ",deductions)
        index=0
        for employee in employees:
            current_employee = Employee.objects.get(id=employee)
            if deductions:
                if len(deductions[index])>0:
                    deduction_amount = Decimal(deductions[index])
                else:
                    deduction_amount = 0
                if Decimal(deduction_amount)>0:
                    # employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=current_employee).last()
                    employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=current_employee).filter(date__lte=to_shift+timedelta(seconds=5)).order_by('-date').first()
                    if employee_final_credit is not None:
                        start_credit_amount = employee_final_credit.final_credit
                    else:
                        start_credit_amount = 0.00
                    employee_credit = EmployeeCredit()
                    employee_credit.date = to_shift + timedelta(seconds=5)
                    employee_credit.current_credit = start_credit_amount
                    employee_credit.item = statements[index]
                    employee_credit.creditor = 0
                    employee_credit.debitor = 0
                    employee_credit.advances_and_deductions = Decimal(deduction_amount)
                    employee_credit.final_credit = Decimal(start_credit_amount)
                    employee_credit.branch = user_branch
                    employee_credit.employee = current_employee
                    employee_credit.reckoning = reckoning
                    # employee_credit.deduction = deduction
                    employee_credit.save()

                    employee_credits_to_update = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=current_employee).filter(date__gt=employee_credit.date)
                    if employee_credits_to_update is not None:
                        previous_final_credit = employee_credit.final_credit
                        for emp_credit in employee_credits_to_update:
                            emp_credit.current_credit = previous_final_credit
                            emp_credit.final_credit = Decimal(previous_final_credit) + Decimal(emp_credit.creditor) - Decimal(emp_credit.debitor)
                            emp_credit.save()
                            previous_final_credit = emp_credit.final_credit

                index+=1
#----------------------------------------------------------------------------------------------------------------------------------------------------
        # messages.success(request, _("Reckoning has been saved successfully"))
        messages.success(request, reckoning.id)
        return redirect("reckoning")

#------------------------------------------------------------delete reckoning--------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
@transaction.atomic
def delete_reckoning(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    reckoning_to_delete = Reckoning.objects.filter(branch=user_branch).get(id=pk)

#disable deleting if there is any reckonings or commissions reckonings after
    reckonings_after = Reckoning.objects.filter(branch=user_branch).filter(id__gt=reckoning_to_delete.id)
    if reckonings_after:
        messages.error(request, _("there is reckonings after this reckoning you cannot delete this reckoning unless you delete every reckoning after"))
        return redirect("reckoning_report")

    commissions_reckonings_after = CommissionReckoning.objects.filter(branch=user_branch).filter(date__gt=reckoning_to_delete.date)
    if commissions_reckonings_after:
        messages.error(request, _("there is commissions reckonings after this reckoning you cannot delete this reckoning unless you delete every commission reckoning after"))
        return redirect("reckoning_report")

#--------update cashier cash progress-------------

    cashier_cash_progress_to_delete = CashierCashProgress.objects.filter(branch=user_branch).get(id=reckoning_to_delete.cashier_cash_progress.id)
    # cashier_cash_progress_to_delete.feed_amount=Decimal(abs(cashier_cash_progress_to_delete.feed_amount)) - Decimal(reckoning_to_delete.deduction_amount)
    # cashier_cash_progress_to_delete.current_cash_amount = Decimal(cashier_cash_progress_to_delete.start_cash_amount) - Decimal(cashier_cash_progress_to_delete.feed_amount)
    # cashier_cash_progress_to_delete.save()

    cashier_cash_progress_before = CashierCashProgress.objects.filter(branch=user_branch).filter(date__lt=cashier_cash_progress_to_delete.date).order_by('-date').first()
    if cashier_cash_progress_before is not None:
        initial_amount = cashier_cash_progress_before.current_cash_amount
    else:
        initial_amount = 0


    # initial_amount = cashier_cash_progress_to_delete.current_cash_amount
    cashier_cash_progress_to_update = CashierCashProgress.objects.filter(branch=user_branch).filter(date__gt=cashier_cash_progress_to_delete.date)
    if cashier_cash_progress_to_update is not None:
        for cashier_cash_progress in cashier_cash_progress_to_update:
            cashier_cash_progress.start_cash_amount = initial_amount
            if cashier_cash_progress.feed_amount is not None:
                if cashier_cash_progress.cashier_feed is not None:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                elif cashier_cash_progress.cashier_deduct is not None:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                else:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(cashier_cash_progress.feed_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            else:
                cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            cashier_cash_progress.save()
            initial_amount = cashier_cash_progress.current_cash_amount

    cashier_cash_progress_to_delete.delete()
#--------update branch credit progress-------------

    branch_credit_progress_to_delete = BranchCreditProgress.objects.filter(branch=user_branch).get(id=reckoning_to_delete.branch_credit_progress.id)
    # branch_credit_progress_before = BranchCreditProgress.objects.filter(branch=user_branch).filter(date__lt=branch_credit_progress_to_delete.date).last()
    branch_credit_progress_before = BranchCreditProgress.objects.filter(branch=user_branch).filter(date__lt=branch_credit_progress_to_delete.date).last()
    if branch_credit_progress_before is not None:
        initial_credit_amount = Decimal(branch_credit_progress_before.final_credit)
    else:
        initial_credit_amount = 0


    # branch_credit_progress_to_delete.total_deductions = Decimal(branch_credit_progress_to_delete.total_deductions) - Decimal(reckoning_to_delete.deduction_amount)
    # initial_credit_amount = Decimal(branch_credit_progress_to_delete.start_credit_amount)
    # total_deposit = initial_credit_amount + Decimal(branch_credit_progress_to_delete.total_deductions)
    # branch_credit_progress_to_delete.total_cash_feed = abs(total_deposit)
    # if initial_credit_amount >= 0:
    #     branch_credit_progress_to_delete.final_credit = abs(total_deposit) - Decimal(branch_credit_progress_to_delete.total_deductions) - initial_credit_amount
    # if initial_credit_amount < 0:
    #     branch_credit_progress_to_delete.final_credit = initial_credit_amount + Decimal(branch_credit_progress_to_delete.total_deductions) + abs(total_deposit)
    # branch_credit_progress_to_delete.save()

    # initial_amount = Decimal(branch_credit_progress_to_delete.final_credit)
    branch_credit_progress_to_update = BranchCreditProgress.objects.filter(branch=user_branch).filter(date__gt=branch_credit_progress_to_delete.date)
    if branch_credit_progress_to_update is not None:
        for branch_credit_progress in branch_credit_progress_to_update:
            branch_credit_progress.start_credit_amount = initial_credit_amount

            credit = Decimal(branch_credit_progress.cash_payment_total) - Decimal(branch_credit_progress.total_paid_commissions) - Decimal(branch_credit_progress.total_remaining_commissions) - Decimal(branch_credit_progress.total_purchases_amount) - Decimal(branch_credit_progress.total_incidental_purchases_amount)
            if branch_credit_progress.cashier_feed is not None:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) + abs(branch_credit_progress.total_cash_feed) + credit
            elif branch_credit_progress.cashier_deduct is not None:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) - abs(branch_credit_progress.total_cash_feed) + credit
            else:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) + branch_credit_progress.total_cash_feed + credit
            branch_credit_progress.save()
            initial_credit_amount = branch_credit_progress.final_credit
    branch_credit_progress_to_delete.delete()

#--------update employee credit -------------

    employee_credits_to_delete = EmployeeCredit.objects.filter(branch=user_branch).filter(reckoning=reckoning_to_delete)

    for employee_credit_to_delete in employee_credits_to_delete:
        # below code is commented because reckoning is not changing the final credit (deductions and advances) so no need to update records

        # employee_credit_before = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee_credit_to_delete.employee).filter(date__lt=employee_credit_to_delete.date).order_by('-date').first()
        # if employee_credit_before is not None:
        #     initial_credit = employee_credit_before.final_credit
        # else:
        #     initial_credit = 0
        # employee_credits_to_update = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee_credit_to_delete.employee).filter(date__gt=employee_credit_to_delete.date)
        # if employee_credits_to_update is not None:
        #     for employee_credit_to_update in employee_credits_to_update:
        #         employee_credit_to_update.current_credit = initial_credit
        #         employee_credit_to_update.final_credit = Decimal(initial_credit) + Decimal(employee_credit_to_update.creditor) - Decimal(employee_credit_to_update.debitor)
        #         employee_credit_to_update.save()
        #         initial_credit = employee_credit_to_update.final_credit
        employee_credit_to_delete.delete()

#--------restore employee commission depending on reckoning detail table-------------
    reckoning_details = ReckoningDetail.objects.filter(reckoning=reckoning_to_delete)
    for reckoning_detail in reckoning_details:
        commission = Commission.objects.filter(branch=user_branch).get(id=reckoning_detail.commission.id)
        commission.paid_amount = Decimal(commission.paid_amount) - Decimal(reckoning_detail.deducted_amount)
        commission.remaining = Decimal(commission.remaining) + Decimal(reckoning_detail.deducted_amount)
        commission.save()


#--------delete reckoning-------------
    reckoning_to_delete.delete()
    messages.success(request, _("Reckoning has been deleted successfully"))
    messages.success(request, _("branch credit progress has been updated"))
    messages.success(request, _("cashier cash progress has been updated"))
    messages.success(request, _("employee commissions has been restored"))
    return redirect("reckoning_report")

#-----------------------------------------------------------cashier reckoning-------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='cashier_cash_progress')
def cashier_reckoning(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).exclude(end_at__isnull=True).order_by('-id')
    employees_id_list = Commission.objects.filter(branch=user_branch).values_list('employee_id').distinct()
    # employees_target_id_list = TargetCommission.objects.filter(branch=user_branch).values_list('employee_id').distinct()
    employees = Employee.objects.filter(branch=user_branch).filter(id__in=employees_id_list)
    # target_employees = Employee.objects.filter(branch=user_branch).filter(id__in=employees_target_id_list)
    if request.method == "POST":
        from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to_shift'))

        employees_id_list = Commission.objects.filter(branch=user_branch).filter(date__range=[from_shift.start_at,to_shift.end_at]).values_list('employee_id').distinct()
        employees = Employee.objects.filter(branch=user_branch).filter(id__in=employees_id_list)

        commissions = Commission.objects.values("employee").filter(branch=user_branch).filter(date__range=[from_shift.start_at,to_shift.end_at]).annotate(total_remaining=Sum("remaining"))
        # target_commissions = TargetCommission.objects.values("employee").filter(branch=user_branch).filter(date__range=[from_shift.start_at,to_shift.end_at]).annotate(total_remaining=Sum("remaining"))
        context = {
            'commissions': commissions,
            # 'target_commissions': target_commissions,
            'employees': employees,
            # 'target_employees': target_employees,
            'shifts': shifts,
            'from_shift':from_shift,
            'to_shift':to_shift
        }

        return render(request,'cashier_reckoning.html',context)

    first_shift = Shift.objects.filter(branch=user_branch).first()
    last_shift = Shift.objects.filter(branch=user_branch).exclude(end_at__isnull=True).last()
    if last_shift.end_at is None:
        last_shift_final = datetime.now()
    else:
        last_shift_final = last_shift.end_at

    commissions = Commission.objects.values("employee").filter(branch=user_branch).filter(date__range=[first_shift.start_at,last_shift_final]).annotate(total_remaining=Sum("remaining"))
    # target_commissions = TargetCommission.objects.values("employee").filter(branch=user_branch).filter(date__range=[first_shift.start_at,last_shift_final]).annotate(total_remaining=Sum("remaining"))
    context = {
        'commissions': commissions,
        # 'target_commissions': target_commissions,
        'employees': employees,
        # 'target_employees': target_employees,
        'shifts': shifts,
    }
    return render(request,'cashier_reckoning.html',context)
#-----------------------------------------------------create cashier reckoning------------------------------------------------
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='cashier_cash_progress')
@transaction.atomic
def create_cashier_reckoning(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    if request.method == "POST":
        employees = request.POST.getlist('employees[]')
        dues = request.POST.getlist('dues[]')
        amounts_to_pay = request.POST.getlist('amounts_to_pay[]')
        remainings = request.POST.getlist('remainings[]')

        if request.POST.get('from'):
            from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from'))
        else:
            from_shift = Shift.objects.filter(branch=user_branch).first()
        if request.POST.get('to'):
            to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to'))
            if to_shift.end_at is None:
                to_shift = datetime.now().replace(microsecond=0)
            else:
                to_shift = to_shift.end_at
        else:
            to_shift = Shift.objects.filter(branch=user_branch).last()
            if to_shift.end_at is None:
                to_shift = datetime.now().replace(microsecond=0)
            else:
                to_shift = to_shift.end_at

        # target_employees = request.POST.getlist('target_employees[]')
        # target_dues = request.POST.getlist('target_dues[]')
        # target_amounts_to_pay = request.POST.getlist('target_amounts_to_pay[]')
        # target_remainings = request.POST.getlist('target_remainings[]')
#------------------------------------------------------update cashier cash progress------------------------------------------------------------------
        total_paid=0
        total_dues=0
        total_remainings=0

        # target_total_paid=0
        # target_total_dues=0
        # target_total_remainings=0

        last_cashier_cash_progress = CashierCashProgress.objects.filter(branch=user_branch).filter(date__lte=to_shift + timedelta(seconds=7)).order_by('-date').first()
        if last_cashier_cash_progress is not None:
            last_cashier_final_cash = last_cashier_cash_progress.current_cash_amount
        else:
            last_cashier_final_cash = 0

        for amount_to_pay in amounts_to_pay:
            total_paid+=Decimal(amount_to_pay)

        # for target_amount_to_pay in target_amounts_to_pay:
        #     target_total_paid+=Decimal(target_amount_to_pay)

        for due in dues:
            total_dues+=Decimal(due)

        # for target_due in target_dues:
        #     target_total_dues+=Decimal(target_due)

        # for target_remaining in target_remainings:
        #     target_total_remainings+=Decimal(target_remaining)


        if total_paid > 0:
            cashier_cash_progress = CashierCashProgress()
            cashier_cash_progress.start_cash_amount = last_cashier_final_cash
            cashier_cash_progress.income_amount = 0
            cashier_cash_progress.feed_amount = 0
            cashier_cash_progress.paid_commissions_amount = total_paid
            cashier_cash_progress.current_cash_amount = last_cashier_final_cash - total_paid
            cashier_cash_progress.date = to_shift + timedelta(seconds=7)
            cashier_cash_progress.branch = user_branch
            cashier_cash_progress.Incidental_purchases_amount = 0
            cashier_cash_progress.purchases_amount = 0
            cashier_cash_progress.save()

            # cashier_final_credit = cashier_cash_progress.current_cash_amount
            cashier_final_credit = last_cashier_final_cash - total_paid
            cashier_cash_after = CashierCashProgress.objects.filter(branch=user_branch).filter(date__gt=cashier_cash_progress.date)

            if cashier_cash_after is not None:
                for cash_after in cashier_cash_after:
                    previous_cash = cash_after.start_cash_amount
                    cash_after.start_cash_amount = cashier_final_credit
                    cash_after.current_cash_amount = Decimal(cash_after.current_cash_amount) - Decimal(previous_cash) + Decimal(cash_after.start_cash_amount)
                    cash_after.save()
                    cashier_final_credit = cash_after.current_cash_amount

        # if target_total_paid > 0:
        #     cashier_cash_progress = CashierCashProgress()
        #     cashier_cash_progress.start_cash_amount = last_cashier_final_cash
        #     cashier_cash_progress.income_amount = 0
        #     cashier_cash_progress.feed_amount = 0
        #     cashier_cash_progress.paid_commissions_amount = target_total_paid
        #     cashier_cash_progress.current_cash_amount = last_cashier_final_cash - target_total_paid
        #     cashier_cash_progress.date = datetime.now()
        #     cashier_cash_progress.branch = user_branch
        #     cashier_cash_progress.Incidental_purchases_amount = 0
        #     cashier_cash_progress.purchases_amount = 0
        #     cashier_cash_progress.save()

#--------------------------------------------------------------create commission reckoning----------------------------------------------------------
        if request.POST.get('from'):
            date_from = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from'))
        else:
            date_from = Shift.objects.filter(branch=user_branch).first()

        if request.POST.get('to'):
            date_to = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to'))
        else:
            date_to = Shift.objects.filter(branch=user_branch).last()

        if total_dues >0:
            commission_reckoning = CommissionReckoning()
            commission_reckoning.total_dues = total_dues
            commission_reckoning.total_paid = total_paid
            commission_reckoning.total_remainings = total_remainings
            commission_reckoning.date_from = date_from.start_at
            commission_reckoning.date_to = date_to.end_at
            commission_reckoning.branch=user_branch
            commission_reckoning.cashier_cash_progress = cashier_cash_progress
            commission_reckoning.save()


        # if target_total_dues >0:
        #     target_commission_reckoning = CommissionReckoning()
        #     target_commission_reckoning.total_dues = target_total_dues
        #     target_commission_reckoning.total_paid = target_total_paid
        #     target_commission_reckoning.total_remainings = target_total_remainings
        #     target_commission_reckoning.date_from = date_from.start_at
        #     target_commission_reckoning.date_to = date_to.end_at
        #     target_commission_reckoning.branch=user_branch
        #     target_commission_reckoning.cashier_cash_progress = cashier_cash_progress
        #     target_commission_reckoning.save()



        index=0
        for employee in employees:
            current_employee = Employee.objects.get(id=employee)
#--------------------------------------------------------------update employee credit table (commission)----------------------------------------------------------
            if Decimal(amounts_to_pay[index])>0:
                employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=current_employee).order_by('-date').first()
                if employee_final_credit is not None:
                    start_credit_amount = employee_final_credit.final_credit
                else:
                    start_credit_amount = 0.00
                employee_credit = EmployeeCredit()
                employee_credit.date = datetime.now().replace(microsecond=0)
                employee_credit.current_credit = start_credit_amount
                employee_credit.item = "commission reckoning"
                employee_credit.creditor = 0
                employee_credit.debitor = amounts_to_pay[index]
                employee_credit.final_credit = Decimal(start_credit_amount) - Decimal(amounts_to_pay[index])
                employee_credit.branch = user_branch
                employee_credit.employee = current_employee
                employee_credit.commission_reckoning = commission_reckoning
                employee_credit.save()

#-------------------------------------------------------------update main commission table-------------------------------------------------------
            if request.POST.get('from'):
                from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from'))
            else:
                from_shift = Shift.objects.filter(branch=user_branch).first()
            if request.POST.get('to'):
                to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to'))
            else:
                to_shift = Shift.objects.filter(branch=user_branch).last()
            commissions = Commission.objects.filter(branch=user_branch).filter(employee=current_employee).filter(date__range=(from_shift.start_at,to_shift.end_at)).filter(remaining__gt=0)
            amount_to_pay = Decimal(amounts_to_pay[index])

            for commission in commissions:

                if amount_to_pay>0:
                    if amount_to_pay > Decimal(commission.remaining):

                        commission_reckoning_detail = CommissionReckoningDetail()
                        commission_reckoning_detail.commission_reckoning = commission_reckoning
                        commission_reckoning_detail.employee = current_employee
                        commission_reckoning_detail.commission = commission
                        commission_reckoning_detail.remaining_dues = remainings[index]
                        commission_reckoning_detail.paid_amount = Decimal(commission.remaining)
                        commission_reckoning_detail.save()
                        if Decimal(commission.remaining) > 0:
                            commission.paid_amount = commission.commission_amount
                            amount_to_pay-= Decimal(commission.remaining)
                            commission.remaining=0
                    else:
                        commission.paid_amount=Decimal(commission.paid_amount)+amount_to_pay
                        commission.remaining-=amount_to_pay
                        commission_reckoning_detail = CommissionReckoningDetail()
                        commission_reckoning_detail.commission_reckoning = commission_reckoning
                        commission_reckoning_detail.employee = current_employee
                        commission_reckoning_detail.commission = commission
                        commission_reckoning_detail.remaining_dues = remainings[index]
                        commission_reckoning_detail.paid_amount = Decimal(amount_to_pay)
                        commission_reckoning_detail.save()
                        amount_to_pay=0

                commission.save()
            index+=1



#----------------------------------------------------------------------------------------------------------------------------------------------------
        # messages.success(request, _("Reckoning has been saved successfully, you can see changes in branch credit and employee credit reports"))
        messages.success(request, commission_reckoning.id)
        return redirect("cashier_cash_progress")

#-----------------------------------------------------create cashier target commissions reckoning------------------------------------------------
# @login_required(login_url='/members/login_user')
# def create_cashier_target_reckoning(request):
#     user_branch = Branch.objects.get(id=request.session['branch_id'])
#     if request.method == "POST":
#         employees = request.POST.getlist('target_employees[]')
#         dues = request.POST.getlist('target_dues[]')
#         amounts_to_pay = request.POST.getlist('target_amounts_to_pay[]')
#         remainings = request.POST.getlist('target_remainings[]')
# #------------------------------------------------------update cashier cash progress------------------------------------------------------------------
#         total_paid=0
#         total_dues=0
#         total_remainings=0
#         last_cashier_cash_progress = CashierCashProgress.objects.filter(branch=user_branch).last()
#         if last_cashier_cash_progress is not None:
#             last_cashier_final_cash = last_cashier_cash_progress.current_cash_amount
#         else:
#             last_cashier_final_cash = 0
#         for amount_to_pay in amounts_to_pay:
#             total_paid+=Decimal(amount_to_pay)

#         for due in dues:
#             total_dues+=Decimal(due)

#         for remaining in remainings:
#             total_remainings+=Decimal(remaining)

#         cashier_cash_progress = CashierCashProgress()
#         # if total_paid > 0:
#         cashier_cash_progress.start_cash_amount = last_cashier_final_cash
#         cashier_cash_progress.income_amount = 0
#         cashier_cash_progress.feed_amount = 0
#         cashier_cash_progress.paid_commissions_amount = total_paid
#         cashier_cash_progress.current_cash_amount = last_cashier_final_cash - total_paid
#         cashier_cash_progress.date = datetime.now()
#         cashier_cash_progress.branch = user_branch
#         cashier_cash_progress.Incidental_purchases_amount = 0
#         cashier_cash_progress.purchases_amount = 0
#         cashier_cash_progress.save()

# #--------------------------------------------------------------create commission reckoning----------------------------------------------------------
#         if request.POST.get('from'):
#             date_from = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from'))
#         else:
#             date_from = Shift.objects.filter(branch=user_branch).first()

#         if request.POST.get('to'):
#             date_to = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to'))
#         else:
#             date_to = Shift.objects.filter(branch=user_branch).last()

#         commission_reckoning = CommissionReckoning()
#         commission_reckoning.total_dues = total_dues
#         commission_reckoning.total_paid = total_paid
#         commission_reckoning.total_remainings = total_remainings
#         commission_reckoning.date_from = date_from.start_at
#         commission_reckoning.date_to = date_to.end_at
#         commission_reckoning.branch=user_branch
#         commission_reckoning.cashier_cash_progress = cashier_cash_progress
#         commission_reckoning.save()


#         index=0
#         for employee in employees:
#             current_employee = Employee.objects.get(id=employee)
# #--------------------------------------------------------------update employee credit table----------------------------------------------------------
#             if Decimal(amounts_to_pay[index])>0:
#                 employee_final_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=current_employee).last()
#                 if employee_final_credit is not None:
#                     start_credit_amount = employee_final_credit.final_credit
#                 else:
#                     start_credit_amount = 0.00
#                 employee_credit = EmployeeCredit()
#                 employee_credit.current_credit = start_credit_amount
#                 employee_credit.item = "target commission reckoning"
#                 employee_credit.creditor = 0
#                 employee_credit.debitor = amounts_to_pay[index]
#                 employee_credit.final_credit = Decimal(start_credit_amount) - Decimal(amounts_to_pay[index])
#                 employee_credit.branch = user_branch
#                 employee_credit.employee = current_employee
#                 employee_credit.commission_reckoning = commission_reckoning
#                 employee_credit.save()

# #-------------------------------------------------------------update main target commission table-------------------------------------------------------
#             if request.POST.get('from'):
#                 from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from'))
#             else:
#                 from_shift = Shift.objects.filter(branch=user_branch).first()
#             if request.POST.get('to'):
#                 to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to'))
#             else:
#                 to_shift = Shift.objects.filter(branch=user_branch).last()
#             commissions = TargetCommission.objects.filter(branch=user_branch).filter(employee=current_employee).filter(date__range=(from_shift.start_at,to_shift.end_at)).filter(remaining__gt=0)
#             amount_to_pay = Decimal(amounts_to_pay[index])
#             print('lllllllllllllllllllllllll: ',len(commissions))

#             for commission in commissions:

#                 if amount_to_pay>0:
#                     if amount_to_pay > Decimal(commission.remaining):

#                         commission_reckoning_detail = CommissionReckoningDetail()
#                         commission_reckoning_detail.commission_reckoning = commission_reckoning
#                         commission_reckoning_detail.employee = current_employee
#                         commission_reckoning_detail.target_commission = commission
#                         commission_reckoning_detail.remaining_dues = remainings[index]
#                         commission_reckoning_detail.paid_amount = Decimal(commission.remaining)
#                         commission_reckoning_detail.save()
#                         amount_to_pay-= Decimal(commission.remaining)

#                         commission.paid_amount+= amount_to_pay
#                         commission.remaining=0
#                         commission.save()
#                     else:
#                         commission.paid_amount=Decimal(commission.paid_amount)+amount_to_pay
#                         commission.remaining-=amount_to_pay
#                         commission_reckoning_detail = CommissionReckoningDetail()
#                         commission_reckoning_detail.commission_reckoning = commission_reckoning
#                         commission_reckoning_detail.employee = current_employee
#                         commission_reckoning_detail.target_commission = commission
#                         commission_reckoning_detail.remaining_dues = remainings[index]
#                         commission_reckoning_detail.paid_amount = Decimal(amount_to_pay)
#                         commission_reckoning_detail.save()
#                         amount_to_pay=0
#                         commission.save()


#             index+=1

# #----------------------------------------------------------------------------------------------------------------------------------------------------
#         # messages.success(request, _("Reckoning has been saved successfully, you can see changes in branch credit and employee credit reports"))
#         messages.success(request, commission_reckoning.id)
#         return redirect("cashier_cash_progress")

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='cashier_cash_progress')
@transaction.atomic
def delete_cashier_reckoning(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    reckoning_to_delete = CommissionReckoning.objects.filter(branch=user_branch).get(id=pk)

 #disable deleting if there is any reckonings or commissions reckonings after
    reckonings_after = Reckoning.objects.filter(branch=user_branch).filter(date__gt=reckoning_to_delete.date)
    if reckonings_after:
        messages.error(request, _("there is reckonings after this reckoning you cannot delete this reckoning unless you delete every reckoning after"))
        return redirect("commissions_reckoning_report")

    commissions_reckonings_after = CommissionReckoning.objects.filter(branch=user_branch).filter(id__gt=reckoning_to_delete.id)
    if commissions_reckonings_after:
        messages.error(request, _("there is commissions reckonings after this reckoning you cannot delete this reckoning unless you delete every commission reckoning after"))
        return redirect("commissions_reckoning_report")

#--------update cashier cash progress-------------

    cashier_cash_progress_to_delete = CashierCashProgress.objects.filter(branch=user_branch).get(id=reckoning_to_delete.cashier_cash_progress.id)
    cashier_cash_progress_before = CashierCashProgress.objects.filter(branch=user_branch).filter(date__lt=cashier_cash_progress_to_delete.date).order_by('-date').first()
    if cashier_cash_progress_before is not None:
        initial_amount = cashier_cash_progress_before.current_cash_amount
    else:
        initial_amount = 0
    # cashier_cash_progress_to_delete.paid_commissions_amount=Decimal(cashier_cash_progress_to_delete.paid_commissions_amount) - Decimal(reckoning_to_delete.paid)
    # cashier_cash_progress_to_delete.current_cash_amount = Decimal(cashier_cash_progress_to_delete.current_cash_amount) + Decimal(cashier_cash_progress_to_delete.paid_commissions_amount)
    # cashier_cash_progress_to_delete.save()

    cashier_cash_progress_to_update = CashierCashProgress.objects.filter(branch=user_branch).filter(date__gt=cashier_cash_progress_to_delete.date)
    if cashier_cash_progress_to_update is not None:
        for cashier_cash_progress in cashier_cash_progress_to_update:
            cashier_cash_progress.start_cash_amount = initial_amount
            if cashier_cash_progress.feed_amount:
                feed_amount = Decimal(abs(cashier_cash_progress.feed_amount))
            else:
                feed_amount=0
            if cashier_cash_progress.cashier_feed is not None:
                cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + Decimal(cashier_cash_progress.income_amount) + feed_amount - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            elif cashier_cash_progress.cashier_deduct is not None:
                cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + Decimal(cashier_cash_progress.income_amount) - feed_amount - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            else:
                cashier_cash_progress.current_cash_amount = Decimal(cashier_cash_progress.start_cash_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(cashier_cash_progress.feed_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)


            cashier_cash_progress.save()
            initial_amount = cashier_cash_progress.current_cash_amount
    cashier_cash_progress_to_delete.delete()

#--------update employee credit -------------

    employee_credits_to_delete = EmployeeCredit.objects.filter(branch=user_branch).filter(commission_reckoning=reckoning_to_delete)

    for employee_credit_to_delete in employee_credits_to_delete:
        employee_credit_before = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee_credit_to_delete.employee).filter(date__lt=employee_credit_to_delete.date).order_by('-date').first()
        if employee_credit_before is not None:
            initial_credit = employee_credit_before.final_credit
        else:
            initial_credit = 0
        employee_credits_to_update = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee_credit_to_delete.employee).filter(date__gt=employee_credit_to_delete.date)
        if employee_credits_to_update is not None:
            for employee_credit_to_update in employee_credits_to_update:
                employee_credit_to_update.current_credit = initial_credit
                employee_credit_to_update.final_credit = Decimal(initial_credit) + Decimal(employee_credit_to_update.creditor) - Decimal(employee_credit_to_update.debitor)
                employee_credit_to_update.save()
                initial_credit = employee_credit_to_update.final_credit
        employee_credit_to_delete.delete()

#--------restore employee commission depending on commission reckoning detail table-------------
    reckoning_details = CommissionReckoningDetail.objects.filter(commission_reckoning=reckoning_to_delete)
    for reckoning_detail in reckoning_details:
        commission = Commission.objects.filter(branch=user_branch).get(id=reckoning_detail.commission.id)
        commission.paid_amount = Decimal(commission.paid_amount) - Decimal(reckoning_detail.paid_amount)
        commission.remaining = Decimal(commission.remaining) + Decimal(reckoning_detail.paid_amount)
        commission.save()

#--------delete commission reckoning-------------
    reckoning_to_delete.delete()
    messages.success(request, _("Commission reckoning has been deleted successfully"))
    messages.success(request, _("employee credit record has been deleted"))
    messages.success(request, _("cashier cash progress has been updated"))
    messages.success(request, _("employee commissions has been restored"))
    return redirect("commissions_reckoning_report")



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='reckoning_report')
def reckoning_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    reckoning_dates = Reckoning.objects.values('date__date').filter(branch=user_branch).distinct()

    # ---------------------------------------------------------
    # Preserve filters across pagination (GET → POST)
    # ---------------------------------------------------------
    if request.GET.get("reckoning_date"):
        request.POST = request.GET
        request.method = "POST"

    # ---------------------------------------------------------
    # FILTERED REQUEST
    # ---------------------------------------------------------
    if request.method == 'POST':
        reckoning_date = request.POST.get('reckoning_date')

        reckonings_qs = Reckoning.objects.filter(
            branch=user_branch,
            date__date=reckoning_date
        ).order_by('-id')

        # Pagination
        paginator = Paginator(reckonings_qs, 15)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)

        context = {
            'page_obj': page_obj,
            'reckonings': page_obj.object_list,
            'selected_reckoning_date': reckoning_date,
            'reckoning_dates': reckoning_dates,
        }
        return render(request, 'reports/reckoning_report.html', context)

    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    reckonings_qs = Reckoning.objects.filter(
        branch=user_branch
    ).order_by('-id')

    paginator = Paginator(reckonings_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'reckonings': page_obj.object_list,
        'reckoning_dates': reckoning_dates,
    }
    return render(request, 'reports/reckoning_report.html', context)




@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='commissions_reckoning_report')
def commissions_reckoning_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    reckoning_dates = CommissionReckoning.objects.values('date__date').filter(branch=user_branch).distinct()

    # ---------------------------------------------------------
    # Preserve filters across pagination (GET → POST)
    # ---------------------------------------------------------
    if request.GET.get("reckoning_date"):
        request.POST = request.GET
        request.method = "POST"

    # ---------------------------------------------------------
    # FILTERED REQUEST
    # ---------------------------------------------------------
    if request.method == 'POST':
        reckoning_date = request.POST.get('reckoning_date')

        reckonings_qs = (
            CommissionReckoning.objects
            .filter(branch=user_branch)
            .filter(date__date=reckoning_date)
            .order_by('-id')
        )

        # Pagination
        paginator = Paginator(reckonings_qs, 15)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)

        context = {
            'page_obj': page_obj,
            'reckonings': page_obj.object_list,
            'selected_reckoning_date': reckoning_date,
            'reckoning_dates': reckoning_dates,
        }
        return render(request, 'reports/commissions_reckoning_report.html', context)

    # ---------------------------------------------------------
    # INITIAL PAGE (NO FILTERS)
    # ---------------------------------------------------------
    reckonings_qs = (
        CommissionReckoning.objects
        .filter(branch=user_branch)
        .order_by('-id')
    )

    paginator = Paginator(reckonings_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'reckonings': page_obj.object_list,
        'reckoning_dates': reckoning_dates,
    }
    return render(request, 'reports/commissions_reckoning_report.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def users(request):
    user_salon = Salon.objects.get(id=request.session['salon'])
    users=CustomUser.objects.filter(user_salon=user_salon).filter(branch_ids__contains=[request.session['branch_id']]).exclude(groups__name__in=['admin'])
    context = {
        'users':users,
    }
    return render(request,'users/index.html',context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def create_user(request):

    form = CreateUserForm()
    branch= Branch.objects.get(id=request.session['branch_id'])

    if request.method == "POST":
        # group = Group.objects.get(id=request.POST.get('groups'))
        group = Group.objects.get(name='cashier')
        if CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(branch_ids__contains=[branch.id]).filter(groups__name=group.name).exists():
            messages.success(request, _("you can not add more than user per group"))
            return redirect("users")
        form = CreateUserForm(request.POST)
        if form.is_valid:
            user = form.save(commit=False)
            user.user_salon = request.user.user_salon
            user.branch_ids.append(branch.id)
            user.save()
            # user.branch.add(branch)
            user.groups.add(group)


            messages.success(request, _("user added successfully"))
            return redirect("users")
    else:
        context = {
            'form':form
        }
        return render(request, 'users/create.html', context)

@login_required(login_url='/members/login_user')
# @allowed_users(allowed_roles=['salon manager'])
def update_user(request, pk):
    user = CustomUser.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, user)
    if deny: return deny
    user_group = user.groups.first()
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
            return redirect('update_user',pk=pk)
        else:
            user_existing = CustomUser.objects.filter(Q(email=email) | Q(username=username) ).filter(~Q(id=pk)).count()
            if user_existing > 0:
                messages.error(request,_('either username or email is already existing'))
                return redirect('update_user',pk=pk)
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.username = username

        if (password1 and not password2) or (password2 and not password1) :
            messages.error(request,_('Please fill both passwords'))
            return redirect('update_user',pk=pk)

        if (password1 and password2) and (password1 != password2):
            messages.error(request,_('Both passwords should be same'))
            return redirect('update_user',pk=pk)

        if (password1 and password2) and (password1 == password2):
            if (len(password1) < 6) or  (len(password2) < 6):
                messages.error(request,_('password length be 6 or more than 6'))
                return redirect('update_user',pk=pk)
            user.set_password(password1)
            user.save()
            messages.error(request,_('success'))
            return redirect('users')

        user.save()
        messages.error(request,_('success'))
        return redirect('users')
    else:
        context = {
                'form':form,
                'user_group':user_group
            }
        return render(request, 'users/update.html', context)


def page_not_found(request):
    return render(request,'page_not_found.html',{})

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def salary_reckoning(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    dates = EmpSalary.objects.filter(branch=user_branch).filter(status="unpaid").values('date__date').distinct()
    # dates = EmpSalary.objects.annotate(month=TruncMonth('date')).values('month').distinct()
    if request.method == 'POST':
        date_str = request.POST.get('date')
        # salary_date = EmpSalary.objects.filter(branch=user_branch).get(id=date_str)
        # date = salary_date.date
        salaries = EmpSalary.objects.filter(branch=user_branch).filter(date__date=date_str).filter(status="unpaid")
        context = {
            'salaries':salaries,
            'dates':dates,
        }
        return render(request,'salary_reckoning.html',context)
    context ={
        'dates':dates,
    }
    return render(request,'salary_reckoning.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
@transaction.atomic
def update_salary(request,pk):
    #----------------------------add new salary reckoning record------------------------
    deduction = request.POST.get('deduction')
    if deduction == "":
        deduction=0
    statement = request.POST.get('statement')
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    empsalary = EmpSalary.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, empsalary)
    if deny: return deny

    salary_reckoning = SalaryReckoning()
    salary_reckoning.empsalary = empsalary
    salary_reckoning.deduction_amount = deduction
    salary_reckoning.statement = statement
    salary_reckoning.employee = empsalary.employee
    salary_reckoning.remaining_amount = Decimal(empsalary.amount) - Decimal(deduction)
    salary_reckoning.branch = user_branch
    salary_reckoning.save()

    #----------------------------change salary status to paid (empsalary)------------------------
    empsalary.status = "paid"
    empsalary.save()
    #------------------------------------add deduction and salary to employee credit------------------
    last_employee_credit = EmployeeCredit.objects.filter(employee=empsalary.employee).order_by('-date').first()
    if last_employee_credit is not None:
        last_employee_final_credit = last_employee_credit.final_credit
    else:
        last_employee_final_credit = 0

    if empsalary.employee.join_date.month == datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0).month and empsalary.employee.join_date.year == datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0).year:
        employee_join_date = empsalary.employee.join_date.date()
        today_date = datetime.now().date()
        no_of_work_days = today_date - employee_join_date
        if empsalary.employee.salary is None:
            salary = 0
        else:
            salary = empsalary.employee.salary
        salary_per_day = Decimal(salary) / 30
        salary = salary_per_day * no_of_work_days.days
    else:
        salary = empsalary.employee.salary

    emp_credit = EmployeeCredit()
    emp_credit.item = "salary entitlement"
    emp_credit.current_credit = last_employee_final_credit
    emp_credit.creditor = Decimal(salary)
    emp_credit.debitor = 0
    emp_credit.final_credit = Decimal(last_employee_final_credit) + Decimal(salary)
    emp_credit.branch = empsalary.employee.branch
    emp_credit.employee = empsalary.employee
    emp_credit.date = datetime.now()
    emp_credit.save()

    last_employee_credit = EmployeeCredit.objects.filter(employee=empsalary.employee).order_by('-date').first()
    if last_employee_credit is not None:
        last_employee_final_credit = last_employee_credit.final_credit
    else:
        last_employee_final_credit = 0

    if Decimal(deduction) > 0:
        employee_credit = EmployeeCredit()
        employee_credit.date = datetime.now().replace(microsecond=0)
        employee_credit.employee = empsalary.employee
        employee_credit.item = statement
        employee_credit.current_credit = last_employee_final_credit
        employee_credit.creditor = 0
        employee_credit.debitor = 0
        employee_credit.advances_and_deductions = deduction
        employee_credit.final_credit = Decimal(last_employee_final_credit)
        employee_credit.branch = user_branch
        employee_credit.save()

    last_employee_credit = EmployeeCredit.objects.filter(employee=empsalary.employee).order_by('-date').first()
    if last_employee_credit is not None:
        last_employee_final_credit = last_employee_credit.final_credit
    else:
        last_employee_final_credit = 0
    employee_credit = EmployeeCredit()
    employee_credit.date = datetime.now().replace(microsecond=0)
    employee_credit.employee = empsalary.employee
    employee_credit.item = "salary"
    employee_credit.current_credit = last_employee_final_credit
    employee_credit.creditor = 0
    employee_credit.debitor = Decimal(empsalary.amount) - Decimal(deduction)
    employee_credit.final_credit = Decimal(last_employee_final_credit) - Decimal(employee_credit.debitor)
    employee_credit.branch = user_branch
    employee_credit.save()

    messages.success(request, _("salary has been paid successfully"))
    return redirect('salary_reckoning')


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def employee_reckoning(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employee = Employee.objects.filter(branch=user_branch).get(id=pk)
    employee_remaining_commissions = Commission.objects.filter(branch=user_branch).filter(employee=employee).aggregate(sum=Sum('remaining')).get('sum')
    if employee_remaining_commissions is not None:
        last_employee_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
        if last_employee_credit:
            last_final_credit = last_employee_credit.final_credit
        else:
            last_final_credit = 0
        employee_credit = EmployeeCredit()
        employee_credit.date = datetime.now().replace(microsecond=0)
        employee_credit.employee = employee
        employee_credit.item = "commission"
        employee_credit.current_credit = last_final_credit
        employee_credit.creditor = 0
        employee_credit.debitor = employee_remaining_commissions
        employee_credit.final_credit = Decimal(last_final_credit) - Decimal(employee_remaining_commissions)
        employee_credit.branch = user_branch
        employee_credit.save()

    else:
        print("this employee has no commissions")
#-------------------------------------------------------------update main commission table-------------------------------------------------------
    commissions = Commission.objects.filter(branch=user_branch).filter(employee=employee).filter(remaining__gt=0)
    remaining_commissions = Decimal(request.POST.get('remaining_commissions'))
    calculated_salary = Decimal(request.POST.get('calculated_salary'))
    if commissions is not None:
        for commission in commissions:
            if remaining_commissions > 0:
                if remaining_commissions > Decimal(commission.remaining):
                    remaining_commissions-=Decimal(commission.remaining)
                    commission.remaining = 0
                else:
                    commission.remaining-=remaining_commissions
                    remaining_commissions=0
            commission.save()

    if calculated_salary > 0:
        last_employee_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
        if last_employee_credit:
            last_final_credit = last_employee_credit.final_credit
        else:
            last_final_credit = 0
        employee_credit = EmployeeCredit()
        employee_credit.date = datetime.now().replace(microsecond=0)
        employee_credit.employee = employee
        employee_credit.item = "salary"
        employee_credit.current_credit = last_final_credit
        employee_credit.creditor = calculated_salary
        employee_credit.debitor = 0
        employee_credit.final_credit = Decimal(last_final_credit) + calculated_salary
        employee_credit.branch = user_branch
        employee_credit.save()

        last_employee_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
        if last_employee_credit:
            last_final_credit = last_employee_credit.final_credit
        else:
            last_final_credit = 0
        employee_credit = EmployeeCredit()
        employee_credit.date = datetime.now().replace(microsecond=0)
        employee_credit.employee = employee
        employee_credit.item = "salary"
        employee_credit.current_credit = last_final_credit
        employee_credit.creditor = 0
        employee_credit.debitor = calculated_salary
        employee_credit.final_credit = Decimal(last_final_credit) - calculated_salary
        employee_credit.branch = user_branch
        employee_credit.save()


#-------------------------------------------update branch credit-------------------------------------------
    remaining_commissions_to_pay = Decimal(request.POST.get('remaining_commissions'))
    if remaining_commissions_to_pay > 0:
        last_credit_progress = BranchCreditProgress.objects.filter(branch=user_branch).order_by('-date').first()
        if last_credit_progress is not None:
            initial_credit = last_credit_progress.final_credit
        else:
            initial_credit = 0

        branch_credit_progress = BranchCreditProgress()
        branch_credit_progress.date = datetime.now().replace(microsecond=0)
        branch_credit_progress.start_credit_amount = initial_credit
        branch_credit_progress.cash_payment_total = 0
        branch_credit_progress.credit_payment_total = 0
        branch_credit_progress.total_income = 0
        branch_credit_progress.total_commissions = 0
        branch_credit_progress.total_paid_commissions = remaining_commissions_to_pay
        branch_credit_progress.total_remaining_commissions = 0
        branch_credit_progress.total_purchases_amount = 0
        branch_credit_progress.total_incidental_purchases_amount = 0
        branch_credit_progress.credit = 0
        branch_credit_progress.total_deductions = 0
        branch_credit_progress.total_cash_feed = 0
        branch_credit_progress.final_credit = Decimal(initial_credit) - remaining_commissions_to_pay
        branch_credit_progress.branch = user_branch
        branch_credit_progress.save()


    employee_total_creditor = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).aggregate(sum=Sum('creditor')).get('sum')
    employee_total_debitor = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).aggregate(sum=Sum('debitor')).get('sum')
    employee_last_credit = EmployeeCredit.objects.filter(branch=user_branch).filter(employee=employee).order_by('-date').first()
    if employee_last_credit is not None:
        employee_final_credit = employee_last_credit.final_credit
    else:
        employee_final_credit = 0

    employee_reckoning = EmployeeReckoning()
    employee_reckoning.employee = employee
    employee_reckoning.user = request.user
    employee_reckoning.total_creditor = employee_total_creditor
    employee_reckoning.total_debitor = employee_total_debitor
    employee_reckoning.final_credit = employee_final_credit
    employee_reckoning.branch=user_branch
    employee_reckoning.save()

    employee.status = "inactive"
    employee.save()

    messages.success(request, _("employee has been paid and turned to inactive successfully"))
    return redirect('employee_credits')

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='salary_path_report')
def salary_path_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    salaries = EmpSalary.objects.filter(branch=user_branch)
    salary_years=[]
    for salary in salaries:
        if salary.date.year not in salary_years:
         salary_years.append(salary.date.year)

    salary_months=[]
    for salary in salaries:
        if salary.date.month not in salary_months:
         salary_months.append(salary.date.month)

    if request.method == "POST":
        employees = Employee.objects.filter(branch=user_branch).exclude(salary=None,fixed_commission=0).exclude(status="inactive")
        selected_year = request.POST.get('year')
        selected_month = request.POST.get('month')
        emp_salaries = EmpSalary.objects.values('employee').filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month).annotate(wage=Coalesce(Sum("amount"),Decimal(0.00)))
        commissions = Commission.objects.values('employee').filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month).annotate(total_remaining=Coalesce(Sum("commission_amount"),Decimal(0.00)))
        # should get deductions and advances from reckoning details for each employee

        reckonings = Reckoning.objects.filter(branch=user_branch).filter(date_from__year=selected_year,date_from__month=selected_month).filter(date_to__year=selected_year,date_to__month=selected_month)
        deductions = ReckoningDetail.objects.values('employee').filter(reckoning__in=reckonings).filter(statement="take deduction").annotate(total_deductions=Sum('deducted_amount'))
        advances = ReckoningDetail.objects.values('employee').filter(reckoning__in=reckonings).filter(statement="take advance").annotate(total_advances=Sum('deducted_amount'))

        empsalaries = EmpSalary.objects.filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month)
        salary_deductions = SalaryReckoning.objects.values('employee').filter(empsalary__in=empsalaries).filter(statement="take deduction").annotate(total_deductions=Sum('deduction_amount'))
        salary_advance_deductions = SalaryReckoning.objects.values('employee').filter(empsalary__in=empsalaries).filter(statement="take advance").annotate(total_deductions=Sum('deduction_amount'))


        total_emp_deduction_amount={}

        for employee in employees:
            total_emp_deduction_amount[employee.id] = 0
            for deduction in deductions:
                if deduction['employee'] == employee.id:
                    if employee.id in total_emp_deduction_amount:
                        total_emp_deduction_amount[employee.id] = deduction["total_deductions"]
                    else:
                        total_emp_deduction_amount[employee.id] = 0




            for salary_deduction in salary_deductions:
                if salary_deduction['employee'] == employee.id:
                    if  employee.id in total_emp_deduction_amount:
                        total_emp_deduction_amount[employee.id] = Decimal(total_emp_deduction_amount[employee.id]) + Decimal(salary_deduction['total_deductions'])
                    else:
                        total_emp_deduction_amount[employee.id] = 0



        total_emp_advance_deduction_amount={}

        for employee in employees:
            total_emp_advance_deduction_amount[employee.id] = 0
            for advance in advances:
                if advance['employee'] == employee.id:
                    if employee.id in total_emp_advance_deduction_amount:
                        total_emp_advance_deduction_amount[employee.id] = advance["total_advances"]
                    else:
                        total_emp_advance_deduction_amount[employee.id] = 0




            for salary_deduction in salary_advance_deductions:
                if salary_deduction['employee'] == employee.id:
                    if  employee.id in total_emp_advance_deduction_amount:
                        total_emp_advance_deduction_amount[employee.id] = Decimal(total_emp_advance_deduction_amount[employee.id]) + Decimal(salary_deduction['total_deductions'])
                    else:
                        total_emp_advance_deduction_amount[employee.id] = 0




        total_dues_dict = {}
        net_amount_dict = {}
        foot_total_dues=0
        foot_total_net=0
        for employee in employees:
            total_emp_commissions = Commission.objects.filter(branch=user_branch).filter(employee=employee).filter(date__year=selected_year,date__month=selected_month).aggregate(sum=Sum('commission_amount')).get('sum')
            total_emp_salaries = EmpSalary.objects.filter(branch=user_branch).filter(employee=employee).filter(date__year=selected_year,date__month=selected_month).aggregate(sum=Sum('amount')).get('sum')
            # total_emp_deductions = EmployeeCredit.objects.filter(employee=employee).filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month).filter(item="take deduction").aggregate(sum=Sum('advances_and_deductions')).get('sum')
            # total_emp_advances = EmployeeCredit.objects.filter(employee=employee).filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month).filter(item="take advance").aggregate(sum=Sum('advances_and_deductions')).get('sum')
            if total_emp_commissions is None:
                total_emp_commissions = 0
            if total_emp_salaries is None:
                total_emp_salaries = 0
            # if total_emp_deductions is None:
            #     total_emp_deductions = 0
            # if total_emp_advances is None:
            #     total_emp_advances = 0

            total_dues_dict[employee.id] = Decimal(total_emp_commissions) + Decimal(total_emp_salaries)
            net_amount_dict[employee.id] = Decimal(total_emp_commissions) + Decimal(total_emp_salaries) - Decimal(total_emp_deduction_amount[employee.id]) - Decimal(total_emp_advance_deduction_amount[employee.id])

            foot_total_dues+= Decimal(total_emp_commissions) + Decimal(total_emp_salaries)
            foot_total_net+= Decimal(total_emp_commissions) + Decimal(total_emp_salaries) - Decimal(total_emp_deduction_amount[employee.id]) - Decimal(total_emp_advance_deduction_amount[employee.id])

        foot_total_salaries = EmpSalary.objects.filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month).aggregate(sum=Sum("amount")).get('sum')
        if foot_total_salaries is None:
            foot_total_salaries=0
        only_commission_emps = Employee.objects.filter(branch=user_branch).filter(deal_type="only commission")

        foot_total_commissions = Commission.objects.filter(branch=user_branch).filter(employee__in=only_commission_emps).filter(date__year=selected_year,date__month=selected_month).aggregate(sum=Sum("commission_amount")).get('sum')
        if foot_total_commissions is None:
            foot_total_commissions=0
        foot_total_dues = Decimal(foot_total_salaries) + Decimal(foot_total_commissions)
        salary_and_commission_emps = Employee.objects.filter(branch=user_branch).filter(deal_type__in=["salary and commission","only salary"])
        foot_total_commissions_for_salary_emps = Commission.objects.filter(branch=user_branch).filter(employee__in=salary_and_commission_emps).filter(date__year=selected_year,date__month=selected_month).aggregate(sum=Sum("commission_amount")).get('sum')


        total_commissions_deductions = ReckoningDetail.objects.filter(reckoning__in=reckonings).filter(statement="take deduction").aggregate(sum=Sum('deducted_amount')).get('sum')
        if total_commissions_deductions is None:
            total_commissions_deductions = 0
        total_salary_deductions = SalaryReckoning.objects.filter(empsalary__in=empsalaries).filter(statement="take deduction").aggregate(sum=Sum('deduction_amount')).get('sum')
        if total_salary_deductions is None:
            total_salary_deductions = 0


        foot_total_deductions = Decimal(total_commissions_deductions) + Decimal(total_salary_deductions)
        if foot_total_deductions is None:
            foot_total_deductions = 0
        # foot_total_advances = Advance.objects.filter(branch=user_branch).filter(date__year=selected_year,date__month=selected_month).aggregate(sum=Sum('amount')).get('sum')

        total_commissions_advances = ReckoningDetail.objects.filter(reckoning__in=reckonings).filter(statement="take advance").aggregate(sum=Sum('deducted_amount')).get('sum')
        if total_commissions_advances is None:
            total_commissions_advances = 0
        total_salary_advances = SalaryReckoning.objects.filter(empsalary__in=empsalaries).filter(statement="take advance").aggregate(sum=Sum('deduction_amount')).get('sum')
        if total_salary_advances is None:
            total_salary_advances = 0

        foot_total_advances = Decimal(total_commissions_advances) + Decimal(total_salary_advances)
        if foot_total_advances is None:
            foot_total_advances = 0

        salon = Salon.objects.get(id=request.session['salon'])
        context = {
        'salary_years':salary_years,
        'salary_months':salary_months,
        'selected_year':selected_year,
        'selected_month':selected_month,
        'employees':employees,
        'emp_salaries':emp_salaries,
        'commissions':commissions,
        'deductions':deductions,
        'advances':advances,
        'total_dues_dict':total_dues_dict,
        'net_amount_dict':net_amount_dict,
        'foot_total_dues':foot_total_dues,
        'foot_total_commissions_for_salary_emps':foot_total_commissions_for_salary_emps,
        'foot_total_dues':foot_total_dues,
        'foot_total_deductions':foot_total_deductions,
        'foot_total_advances':foot_total_advances,
        'foot_total_net':foot_total_net,
        'salon':salon,
        'total_emp_deduction_amount':total_emp_deduction_amount,
        'total_emp_advance_deduction_amount':total_emp_advance_deduction_amount,
        'salary_advance_deductions':salary_advance_deductions
        }
        return render(request,'reports/salary_path_report.html',context)

    context={
        'salary_years':salary_years,
        'salary_months':salary_months,
    }
    return render(request,'reports/salary_path_report.html',context)


def print_reckoning(request,pk):
    # user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employees = Employee.objects.filter(branch=user_branch).filter(status='active')
    reckoning = Reckoning.objects.filter(branch=user_branch).get(id=pk)
    template_path='reports/print_reckoning.html'

    previous_rekoning = Reckoning.objects.filter(branch=user_branch).filter(id__lt=reckoning.id).last()
    if previous_rekoning is not None:
        mydate_from = previous_rekoning.date
    else:
        first_shift = Shift.objects.filter(branch=user_branch).first()
        if first_shift is not None:
            mydate_from = first_shift.start_at
        else:
            mydate_from = datetime.now()

    cash_income_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(reckoning.date_from,reckoning.date_to)).filter(payment_method='cash').aggregate(sum=Sum(F('total') - F('tips'),output_field=FloatField())).get('sum')
    cash_income_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(reckoning.date_from,reckoning.date_to)).filter(tips_payment_method='cash').aggregate(sum=Sum('tips')).get('sum')

    if cash_income_orders is None:
        cash_income_orders = 0

    if cash_income_tips is None:
        cash_income_tips = 0

    cash_income = Decimal(cash_income_orders) + Decimal(cash_income_tips)

    if cash_income is None:
        cash_income = 0
    total_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('commission_amount')).get('sum')
    if total_commissions is None:
        total_commissions = 0
    total_purchases = Purchase.objects.filter(branch=user_branch).filter(date_created__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('total')).get('sum')
    if total_purchases is None:
        total_purchases = 0
    total_incidental_purchases = IncidentalPurchase.objects.filter(branch=user_branch).filter(date_created__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('total')).get('sum')
    if total_incidental_purchases is None:
        total_incidental_purchases = 0
    credit = Decimal(cash_income) - Decimal(total_commissions) - Decimal(total_purchases) - Decimal(total_incidental_purchases)

    reckoning_details = ReckoningDetail.objects.values('employee','statement').filter(reckoning = reckoning).annotate(total_remaining=Sum('remaining_dues'),total_deduction=Sum('deducted_amount'))
    total_remaining_commissions = ReckoningDetail.objects.filter(reckoning=reckoning).aggregate(sum=Sum('remaining_dues')).get('sum')

    cashier_credit = CashierCashProgress.objects.filter(branch=user_branch).filter(date__date=reckoning.date_to.date()).order_by('-date').first()
    final_cashier_credit = cashier_credit.current_cash_amount
    # total_remainings = Reckoning.objects.filter(branch = user_branch).filter(date__date__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('remaining_amount')).get('sum')
    # total_deductions = Reckoning.objects.filter(branch = user_branch).filter(date__date__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('deduction_amount')).get('sum')

    context={
        'cash_income': cash_income,
        'total_commissions': total_commissions,
        'total_purchases': total_purchases,
        'total_incidental_purchases': total_incidental_purchases,
        'credit': credit,
        'branch': user_branch.name,
        # 'salon': user_salon,
        'employees': employees,
        'reckoning_details': reckoning_details,
        'reckoning':reckoning,
        'total_remaining_commissions':total_remaining_commissions,
        'final_cashier_credit':final_cashier_credit,
        # 'total_remainings': total_remainings,
        # 'total_deductions': total_deductions,
        # 'selected_from_date': selected_from_date,
        # 'selected_to_date': selected_to_date,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="reckoning_print"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response



def print_cashier_reckoning(request,pk):
    # user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employees = Employee.objects.filter(branch=user_branch).filter(status='active')
    reckoning = CommissionReckoning.objects.filter(branch=user_branch).get(id=pk)
    template_path='reports/print_cashier_reckoning.html'

    previous_rekoning = CommissionReckoning.objects.filter(branch=user_branch).filter(id__lt=reckoning.id).last()
    if previous_rekoning is not None:
        mydate_from = previous_rekoning.date
    else:
        first_shift = Shift.objects.filter(branch=user_branch).first()
        if first_shift is not None:
            mydate_from = first_shift.start_at
        else:
            mydate_from = datetime.now()


    reckoning_details = CommissionReckoningDetail.objects.values('employee').filter(commission_reckoning = reckoning).annotate(total_remaining=Sum('remaining_dues'),total_paid=Sum('paid_amount'))

    # total_remainings = Reckoning.objects.filter(branch = user_branch).filter(date__date__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('remaining_amount')).get('sum')
    # total_deductions = Reckoning.objects.filter(branch = user_branch).filter(date__date__range=(reckoning.date_from,reckoning.date_to)).aggregate(sum=Sum('deduction_amount')).get('sum')

    context={
        'branch': user_branch.name,
        # 'salon': user_salon,
        'employees': employees,
        'reckoning_details': reckoning_details,
        'reckoning':reckoning,
        # 'total_remainings': total_remainings,
        # 'total_deductions': total_deductions,
        # 'selected_from_date': selected_from_date,
        # 'selected_to_date': selected_to_date,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="commission_reckoning_print"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_service_providor')
def service_providers(request):
    providers_qs = ServiceProvider.objects.all().order_by('-id')

    paginator = Paginator(providers_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    current_url = resolve(request.path_info).url_name

    context = {
        'page_obj': page_obj,
        'providers': page_obj.object_list,
        'current_url': current_url,
    }
    return render(request, 'service_providers/index.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_service_providor')
def create_service_provider(request):

    if request.method == "POST":
        form = ServiceProviderForm(request.POST)
        if form.is_valid:
            provider = form.save(commit=False)
            # provider.salon = request.user.salon
            provider.save()
            # if request.is_ajax():
            #     return JsonResponse({'provider_name':provider.name,'provider_id':provider.id,'provider_phone':provider.phone})
            # else:
            messages.success(request, _("service provider added successfully"))
            print('asdfasdfasdfasdfasdfasdf: ',request.session['previous_url'])
            if 'create_taxable_general_expenses' in request.session['previous_url']:
                return redirect("create_taxable_general_expenses")
            elif 'create_untaxable_general_expenses' in request.session['previous_url']:
                return redirect("create_untaxable_general_expenses")
            else:
                return redirect("service_providers")

    else:
        request.session['previous_url'] = request.META.get('HTTP_REFERER')
        form = ServiceProviderForm()
        context = {
            'form':form
        }
        return render(request, 'service_providers/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_service_providor')
def update_service_provider(request, pk):
        provider = ServiceProvider.objects.get(id=pk)
    # Reusable permission check
    # =======================
        deny = check_branch_access(request, provider)
        if deny: return deny
        form = ServiceProviderForm(instance=provider)

        if request.method == "POST":
            if form.is_valid:
                form = ServiceProviderForm(request.POST,instance=provider)
                provider= form.save(commit= False)
                provider.save()
                messages.success(request, _("service provider updated successfully"))
                return redirect("service_providers")
        else:
            context = {
                    'form':form
                }
            return render(request, 'service_providers/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_service_providor')
def delete_service_provider(request, pk):
    provider = ServiceProvider.objects.get(id=pk)
    # Reusable permission check
    # =======================
    deny = check_branch_access(request, provider)
    if deny: return deny
    if request.method == "POST":
        provider.delete()
        messages.success(request, _("service provider deleted successfully"))
        return redirect("service_providers")


    context = {
        'provider' : provider
    }
    return render(request, 'service_providers/delete_confirm.html', context)


@login_required(login_url='/members/login_user')
def general_expenses_items(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    items = GeneralExpensesItem.objects.filter(branch=user_branch)
    context={
        'items': items,
    }
    return render(request,'general_expenses_items/index.html',context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses_items')
def create_general_expenses_item(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    form = GeneralExpensesItemForm()

    if request.method == "POST":
        form = GeneralExpensesItemForm(request.POST)
        if form.is_valid:
            item = form.save(commit=False)
            item.branch = user_branch
            item.save()
            # if request.is_ajax():
            #     return JsonResponse({'provider_name':provider.name,'provider_id':provider.id,'provider_phone':provider.phone})
            # else:
            messages.success(request, _("general expenses item added successfully"))
            return redirect("general_expenses_items")

    else:
        context = {
            'form':form
        }
        return render(request, 'general_expenses_items/create.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses_items')
def update_general_expenses_item(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    item = GeneralExpensesItem.objects.filter(branch=user_branch).get(id=pk)
    form = GeneralExpensesItemForm(instance=item)

    if request.method == "POST":
        if form.is_valid:
            form = GeneralExpensesItemForm(request.POST,instance=item)
            item= form.save(commit= False)
            item.save()
            messages.success(request, _("general expenses item updated successfully"))
            return redirect("general_expenses_items")
    else:
        context = {
                'form':form
            }
        return render(request, 'general_expenses_items/update.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses_items')
def delete_general_expenses_item(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    item = GeneralExpensesItem.objects.filter(branch=user_branch).get(id=pk)
    if request.method == "POST":
        item.delete()
        messages.success(request, _("general expenses item deleted successfully"))
        return redirect("general_expenses_items")


    context = {
        'item' : item
    }
    return render(request, 'general_expenses_items/delete_confirm.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses')
def taxable_general_expenses(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    expenses_qs = GeneralExpense.objects.filter(
        branch=user_branch,
        vat_amount__gt=0
    ).order_by('-id')

    paginator = Paginator(expenses_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'general_expenses': page_obj.object_list,
    }
    return render(request, 'taxable_general_expenses/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses')
def create_taxable_general_expenses(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    # user_salon = Salon.objects.get(id=request.session['salon'])
    if request.method == "POST":
        item = GeneralExpensesItem.objects.filter(branch=user_branch).get(id=request.POST.get('item'))
        provider = ServiceProvider.objects.get(id=request.POST.get('provider'))
        total_ex_vat = request.POST.get('total_ex_vat')
        vat_amount = request.POST.get('vat_amount')
        total_with_vat = request.POST.get('total_with_vat')

        general_expense = GeneralExpense()
        general_expense.item = item
        general_expense.item_name = item.name
        general_expense.service_provider = provider
        general_expense.total_ex_vat = total_ex_vat
        general_expense.vat_amount = vat_amount
        general_expense.total = total_with_vat
        general_expense.branch = user_branch
        general_expense.save()

        messages.success(request, _("general expense invoice added successfully"))
        return redirect("taxable_general_expenses")

    items = GeneralExpensesItem.objects.filter(branch=user_branch).filter(tax_status=True)
    service_providers = ServiceProvider.objects.filter(tax_status=True)
    context={
        'items': items,
        'service_providers': service_providers,
    }
    return render(request,'taxable_general_expenses/create.html',context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses')
def delete_taxable_general_expenses(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    general_expense = GeneralExpense.objects.filter(branch=user_branch).get(id=pk)
    if request.method == "POST":

        general_expense.delete()

        messages.success(request, _("general expense invoice deleted successfully"))
        return redirect("taxable_general_expenses")
    context = {
        'general_expense' : general_expense,
    }
    return render(request, 'taxable_general_expenses/delete_confirm.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses')
def untaxable_general_expenses(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    expenses_qs = (
        GeneralExpense.objects
        .filter(branch=user_branch)
        .filter(vat_amount=0)
        .order_by('-id')
    )

    # Pagination
    paginator = Paginator(expenses_qs, 15)  # 50 rows per page
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'general_expenses': page_obj.object_list,
    }
    return render(request, 'untaxable_general_expenses/index.html', context)



@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses')
def create_untaxable_general_expenses(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    user_salon = Salon.objects.get(id=request.session['salon'])
    if request.method == "POST":
        item = GeneralExpensesItem.objects.filter(branch=user_branch).get(id=request.POST.get('item'))
        provider = ServiceProvider.objects.filter(salon=user_salon).get(id=request.POST.get('provider'))
        total_ex_vat = request.POST.get('total_ex_vat')

        general_expense = GeneralExpense()
        general_expense.item = item
        general_expense.item_name = item.name
        general_expense.service_provider = provider
        general_expense.total_ex_vat = total_ex_vat
        general_expense.branch = user_branch
        general_expense.save()

        messages.success(request, _("general expense invoice added successfully"))
        return redirect("untaxable_general_expenses")

    items = GeneralExpensesItem.objects.filter(branch=user_branch).filter(tax_status=False)
    service_providers = ServiceProvider.objects.filter(salon=user_salon).filter(tax_status=False)
    context={
        'items': items,
        'service_providers': service_providers,
    }
    return render(request,'untaxable_general_expenses/create.html',context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='general_expenses')
def delete_untaxable_general_expenses(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    general_expense = GeneralExpense.objects.filter(branch=user_branch).get(id=pk)
    if request.method == "POST":

        general_expense.delete()

        messages.success(request, _("general expense invoice deleted successfully"))
        return redirect("untaxable_general_expenses")
    context = {
        'general_expense' : general_expense,
    }
    return render(request, 'untaxable_general_expenses/delete_confirm.html', context)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def cashier_feeds(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    feeds_qs = CashierFeed.objects.filter(
        branch=user_branch
    ).order_by('-id')

    paginator = Paginator(feeds_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "cashier_feeds": page_obj.object_list,
    }
    return render(request, 'cashier/cashier_feeds.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def cashier_deducts(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    deducts_qs = CashierDeduct.objects.filter(
        branch=user_branch
    ).order_by('-id')

    paginator = Paginator(deducts_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "cashier_deducts": page_obj.object_list,
    }
    return render(request, 'cashier/cashier_deducts.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
@transaction.atomic
def create_cashier_feed(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    feed_amount = request.POST.get("amount")
    statement = request.POST.get("statement")
    last_branch_credit = BranchCreditProgress.objects.filter(branch=user_branch).order_by('-date').first()
    if last_branch_credit is not None:
        last_final_credit = Decimal(last_branch_credit.final_credit)
    else:
        last_final_credit = 0

    last_cashier_cash = CashierCashProgress.objects.filter(branch=user_branch).order_by('-date').first()
    if last_cashier_cash is not None:
        last_final_cash = Decimal(last_cashier_cash.current_cash_amount)
    else:
        last_final_cash = 0


    cashier_feed = CashierFeed()
    cashier_feed.amount = feed_amount
    cashier_feed.statement = statement
    cashier_feed.branch = user_branch
    cashier_feed.cashier_start_credit = last_final_cash
    cashier_feed.cashier_final_credit = last_final_cash + Decimal(feed_amount)
    cashier_feed.save()


    branch_credit_progress = BranchCreditProgress()
    branch_credit_progress.start_credit_amount = last_final_credit
    branch_credit_progress.total_cash_feed = feed_amount
    branch_credit_progress.final_credit = last_final_credit + Decimal(feed_amount)
    branch_credit_progress.branch = user_branch
    branch_credit_progress.cashier_feed = cashier_feed
    branch_credit_progress.date = datetime.now().replace(microsecond=0)
    branch_credit_progress.save()

    cashier_cash_progress = CashierCashProgress()
    cashier_cash_progress.start_cash_amount = last_final_cash
    cashier_cash_progress.feed_amount = feed_amount
    cashier_cash_progress.current_cash_amount = last_final_cash + Decimal(feed_amount)
    cashier_cash_progress.branch = user_branch
    cashier_cash_progress.cashier_feed = cashier_feed
    cashier_cash_progress.date=datetime.now().replace(microsecond=0)
    cashier_cash_progress.save()

    cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(groups__name="cashier").filter(branch_ids__contains = user_branch.id).first()
    if cashier is not None:
        cashier.cashier_cash+=Decimal(feed_amount)
        cashier.save()



    messages.success(request, cashier_feed.id)
    # messages.success(request, _("you have successfully add amount to cashier cash"))
    return redirect("branch_credit_progress")


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
@transaction.atomic
def create_cashier_deduct(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    deduct_amount = request.POST.get("amount")
    statement = request.POST.get("statement")
    last_branch_credit = BranchCreditProgress.objects.filter(branch=user_branch).order_by('-date').first()
    if last_branch_credit is not None:
        last_final_credit = Decimal(last_branch_credit.final_credit)
    else:
        last_final_credit = 0

    last_cashier_cash = CashierCashProgress.objects.filter(branch=user_branch).order_by('-date').first()
    if last_cashier_cash is not None:
        last_final_cash = Decimal(last_cashier_cash.current_cash_amount)
    else:
        last_final_cash = 0

    if last_final_cash < Decimal(deduct_amount):
        messages.error(request, _("the amount is greater than cashier cash, please enter amount less or equal to cashier cash"))
        return redirect("branch_credit_progress")



    cashier_deduct = CashierDeduct()
    cashier_deduct.amount = deduct_amount
    cashier_deduct.branch = user_branch
    cashier_deduct.statement = statement
    cashier_deduct.cashier_start_credit = last_final_cash
    cashier_deduct.cashier_final_credit = last_final_cash - Decimal(deduct_amount)
    cashier_deduct.save()


    branch_credit_progress = BranchCreditProgress()
    branch_credit_progress.start_credit_amount = last_final_credit
    branch_credit_progress.total_cash_feed = deduct_amount
    branch_credit_progress.final_credit = last_final_credit - Decimal(deduct_amount)
    branch_credit_progress.branch = user_branch
    branch_credit_progress.cashier_deduct = cashier_deduct
    branch_credit_progress.date = datetime.now().replace(microsecond=0)
    branch_credit_progress.save()

    cashier_cash_progress = CashierCashProgress()
    cashier_cash_progress.start_cash_amount = last_final_cash
    cashier_cash_progress.feed_amount = -Decimal(deduct_amount)
    cashier_cash_progress.current_cash_amount = last_final_cash - Decimal(deduct_amount)
    cashier_cash_progress.branch = user_branch
    cashier_cash_progress.cashier_deduct = cashier_deduct
    cashier_cash_progress.date=datetime.now().replace(microsecond=0)
    cashier_cash_progress.save()

    cashier = CustomUser.objects.filter(user_salon_id=request.session["salon"]).filter(groups__name="cashier").filter(branch_ids__contains = user_branch.id).first()
    if cashier is not None:
        cashier.cashier_cash-=Decimal(deduct_amount)
        cashier.save()



    messages.info(request, cashier_deduct.id)
    # messages.success(request, _("you have successfully add amount to cashier cash"))
    return redirect("branch_credit_progress")

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def delete_cashier_feed(request,pk):
    branch = Branch.objects.get(id=request.session['branch_id'])
    cashier_feed = CashierFeed.objects.filter(branch=branch).get(id=pk)

    branch_credit_to_delete = BranchCreditProgress.objects.filter(branch=branch).filter(cashier_feed = cashier_feed).first()
    cashier_cash_to_delete = CashierCashProgress.objects.filter(branch=branch).filter(cashier_feed = cashier_feed).first()

    branch_credit_records_to_update = BranchCreditProgress.objects.filter(branch=branch).filter(date__gt=branch_credit_to_delete.date)
    cashier_cash_records_to_update = CashierCashProgress.objects.filter(branch=branch).filter(date__gt=cashier_cash_to_delete.date)

    branch_credit_before = BranchCreditProgress.objects.filter(branch=branch).filter(date__lt=branch_credit_to_delete.date).order_by('-date').first()
    if branch_credit_before is not None:
        initial_credit_amount = Decimal(branch_credit_before.final_credit)
    else:
        initial_credit_amount = 0

    cashier_cash_before = CashierCashProgress.objects.filter(branch=branch).filter(date__lt=cashier_cash_to_delete.date).order_by('-date').first()
    if cashier_cash_before is not None:
        initial_amount = Decimal(cashier_cash_before.current_cash_amount)
    else:
        initial_amount = 0
#---------------------------------------------------------------------update cashier cash progress------------------------------------------------------------------------------
    if cashier_cash_records_to_update is not None:
        for cashier_cash_progress in cashier_cash_records_to_update:
            cashier_cash_progress.start_cash_amount = initial_amount
            if cashier_cash_progress.feed_amount is not None:
                if cashier_cash_progress.cashier_feed is not None:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                elif cashier_cash_progress.cashier_deduct is not None:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                else:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(cashier_cash_progress.feed_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            else:
                cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            cashier_cash_progress.save()
            initial_amount = cashier_cash_progress.current_cash_amount
#----------------------------------------------------------------------update branch credit progress-----------------------------------------------------------------------------
    if branch_credit_records_to_update is not None:
        for branch_credit_progress in branch_credit_records_to_update:
            branch_credit_progress.start_credit_amount = initial_credit_amount

            credit = Decimal(branch_credit_progress.cash_payment_total) - Decimal(branch_credit_progress.total_paid_commissions) - Decimal(branch_credit_progress.total_remaining_commissions) - Decimal(branch_credit_progress.total_purchases_amount) - Decimal(branch_credit_progress.total_incidental_purchases_amount)
            if branch_credit_progress.cashier_feed is not None:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) + abs(branch_credit_progress.total_cash_feed) + credit
            elif branch_credit_progress.cashier_deduct is not None:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) - abs(branch_credit_progress.total_cash_feed) + credit
            else:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) + branch_credit_progress.total_cash_feed + credit
            branch_credit_progress.save()
            initial_credit_amount = branch_credit_progress.final_credit

    branch_credit_to_delete.delete()
    cashier_cash_to_delete.delete()
    cashier_feed.delete()

    messages.info(request, _("cashier feed has been deleted successfully"))
    return redirect("cashier_feeds")


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def delete_cashier_deduct(request,pk):
    branch = Branch.objects.get(id=request.session['branch_id'])
    cashier_deduct = CashierDeduct.objects.filter(branch=branch).get(id=pk)

    branch_credit_to_delete = BranchCreditProgress.objects.filter(branch=branch).filter(cashier_deduct = cashier_deduct).first()
    cashier_cash_to_delete = CashierCashProgress.objects.filter(branch=branch).filter(cashier_deduct = cashier_deduct).first()

    branch_credit_records_to_update = BranchCreditProgress.objects.filter(branch=branch).filter(date__gt=branch_credit_to_delete.date)
    cashier_cash_records_to_update = CashierCashProgress.objects.filter(branch=branch).filter(date__gt=cashier_cash_to_delete.date)

    branch_credit_before = BranchCreditProgress.objects.filter(branch=branch).filter(date__lt=branch_credit_to_delete.date).order_by('-date').first()
    if branch_credit_before is not None:
        initial_credit_amount = Decimal(branch_credit_before.final_credit)
    else:
        initial_credit_amount = 0

    cashier_cash_before = CashierCashProgress.objects.filter(branch=branch).filter(date__lt=cashier_cash_to_delete.date).order_by('-date').first()
    if cashier_cash_before is not None:
        initial_amount = Decimal(cashier_cash_before.current_cash_amount)
    else:
        initial_amount = 0
#---------------------------------------------------------------------update cashier cash progress------------------------------------------------------------------------------
    if cashier_cash_records_to_update is not None:
        for cashier_cash_progress in cashier_cash_records_to_update:
            cashier_cash_progress.start_cash_amount = initial_amount
            if cashier_cash_progress.feed_amount is not None:
                if cashier_cash_progress.cashier_feed is not None:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                elif cashier_cash_progress.cashier_deduct is not None:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(abs(cashier_cash_progress.feed_amount)) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
                else:
                    cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) + Decimal(cashier_cash_progress.feed_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            else:
                cashier_cash_progress.current_cash_amount = Decimal(initial_amount) + Decimal(cashier_cash_progress.income_amount) - Decimal(cashier_cash_progress.purchases_amount) - Decimal(cashier_cash_progress.Incidental_purchases_amount) - Decimal(cashier_cash_progress.paid_commissions_amount)
            cashier_cash_progress.save()
            initial_amount = cashier_cash_progress.current_cash_amount
#----------------------------------------------------------------------update branch credit progress-----------------------------------------------------------------------------
    if branch_credit_records_to_update is not None:
        for branch_credit_progress in branch_credit_records_to_update:
            branch_credit_progress.start_credit_amount = initial_credit_amount

            credit = Decimal(branch_credit_progress.cash_payment_total) - Decimal(branch_credit_progress.total_paid_commissions) - Decimal(branch_credit_progress.total_remaining_commissions) - Decimal(branch_credit_progress.total_purchases_amount) - Decimal(branch_credit_progress.total_incidental_purchases_amount)
            if branch_credit_progress.cashier_feed is not None:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) + abs(branch_credit_progress.total_cash_feed) + credit
            elif branch_credit_progress.cashier_deduct is not None:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) - abs(branch_credit_progress.total_cash_feed) + credit
            else:
                branch_credit_progress.final_credit = initial_credit_amount + Decimal(branch_credit_progress.total_deductions) + branch_credit_progress.total_cash_feed + credit
            branch_credit_progress.save()
            initial_credit_amount = branch_credit_progress.final_credit

    branch_credit_to_delete.delete()
    cashier_cash_to_delete.delete()
    cashier_deduct.delete()

    messages.info(request, _("cashier deduct has been deleted successfully"))
    return redirect("cashier_deducts")



def print_deduction(request,pk):
    user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    deduction = Deduction.objects.filter(branch=user_branch).get(id=pk)
    template_path='deductions/print_deduction.html'
    context={
        'branch': user_branch.name,
        'salon': user_salon,
        'deduction': deduction,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="deduction_print.pdf"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response


def print_advance(request,pk):
    user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    advance = Advance.objects.filter(branch=user_branch).get(id=pk)
    template_path='advances/print_advance.html'
    context={
        'branch': user_branch.name,
        'salon': user_salon,
        'advance': advance,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="advance_print.pdf"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response


def print_cashier_feed(request,pk):
    user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    cashier_feed = CashierFeed.objects.filter(branch=user_branch).get(id=pk)
    cashier_cash_with_feed = CashierCashProgress.objects.filter(branch=user_branch).get(cashier_feed=cashier_feed.id)
    cashier_cash_before_feed = CashierCashProgress.objects.filter(branch=user_branch).filter(id__lt=cashier_cash_with_feed.id).last()
    if cashier_cash_before_feed is not None:
        cash_before_feed = cashier_cash_before_feed.current_cash_amount
    else:
        cash_before_feed = 0
    template_path='cashier/print_cashier_feed.html'
    context={
        'branch': user_branch.name,
        'salon': user_salon,
        'cashier_feed': cashier_feed,
        'cash_before_feed': cash_before_feed,
        'cashier_cash_with_feed': cashier_cash_with_feed,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="cashier_feed.pdf"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response

def print_cashier_deduct(request,pk):
    user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    cashier_deduct = CashierDeduct.objects.filter(branch=user_branch).get(id=pk)
    cashier_cash_with_deduct = CashierCashProgress.objects.filter(branch=user_branch).get(cashier_deduct=cashier_deduct.id)
    cashier_cash_before_deduct = CashierCashProgress.objects.filter(branch=user_branch).filter(id__lt=cashier_cash_with_deduct.id).last()
    if cashier_cash_before_deduct is not None:
        cash_before_deduct = cashier_cash_before_deduct.current_cash_amount
    else:
        cash_before_deduct = 0
    template_path='cashier/print_cashier_deduct.html'
    context={
        'branch': user_branch.name,
        'salon': user_salon,
        'cashier_deduct': cashier_deduct,
        'cash_before_deduct': cash_before_deduct,
        'cashier_cash_with_deduct': cashier_cash_with_deduct,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="cashier_deduct.pdf"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response


def employees_reckonings_list(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employees_reckonings = EmployeeReckoning.objects.filter(branch=user_branch)
    context = {
        'employees_reckonings': employees_reckonings
    }
    return render(request,'employees/employees_reckonings_list.html',context)


def print_employee_reckoning(request,pk):
    user_salon = Salon.objects.get(id=request.session['salon'])
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    employee_reckoning = EmployeeReckoning.objects.filter(branch=user_branch).get(id=pk)
    template_path='employees/print_employee_reckoning.html'
    context={
        'branch': user_branch.name,
        'salon': user_salon,
        'employee_reckoning': employee_reckoning,
        }
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'filename="employee_reckoning.pdf"' #open only
    # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    template=get_template(template_path)
    html=template.render(context)
    httpConfig.save_keys('nosslcheck', True)
    pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    if pisa_status.err:
        return HttpResponse('errors'+html)
    return response


@login_required(login_url='/members/login_user')
@xframe_options_exempt
def get_print(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    try:
        order = Order.objects.filter(branch=user_branch).get(id=pk)
    except Order.DoesNotExist:
        HttpResponse('505 order not found')
#------------------------------------------------------------- TLV (Tag Length Value) encryptions --------------------------------------------
    fatoora_obj = Fatoora(
        seller_name=order.branch.salon.name,
        tax_number=order.branch.salon.tax_number, # or "1234567891"
        invoice_date=order.date_created,
        total_amount=order.total, # or 100.0, 100.00, "100.0", "100.00"
        tax_amount=order.vat_amount, # or 15.0, 15.00, "15.0", "15.00"
    )
    order_invoice = Invoice.objects.filter(invoice_number = order.invoice_no).first()
    if order_invoice:
        base_tlv = order_invoice.qr_data
    else:
        base_tlv = fatoora_obj.base64
#---------------------------------------------------------------------------------------------------------------------------------------------
    total_no_vat = Decimal(order.total) - Decimal(order.vat_amount)
    total_no_vat_no_discount = total_no_vat + Decimal(order.discount)
    # template_path='orders/invoice.html'
    # cashier_name = request.user.first_name +" "+ request.user.last_name
    s_total=0
    p_total=0
    services_total=0
    order_services = OrderService.objects.filter(order=order)
    order_products = OrderProduct.objects.filter(order=order)
    if order_services:
        for order_service in order_services:
            s_total = s_total + (Decimal(order_service.sale_price)*order_service.quantity)
    if order_products:
        for order_product in order_products:
            p_total = p_total + Decimal(order_product.sale_price)

    services_total = s_total + p_total

    context={
        'order':order,
        'total_no_vat':total_no_vat,
        'total_no_vat_no_discount':total_no_vat_no_discount,
        'link': request.build_absolute_uri(),
        # 'cashier_name': order.user.first_name+" "+order.user.last_name,
        'cashier_name': "cachier",
        'base_tlv':base_tlv,
        'services_total':services_total,
        }
    return render(request,'orders/invoice.html',context)


@login_required(login_url='/members/login_user')
@xframe_options_exempt
def get_purchases_print(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    try:
        purchase = Purchase.objects.filter(branch=user_branch).get(id=pk)
    except Purchase.DoesNotExist:
        HttpResponse('505 purchase not found')
#------------------------------------------------------------- TLV (Tag Length Value) encryptions --------------------------------------------
    # fatoora_obj = Fatoora(
    #     seller_name=order.salon.name,
    #     tax_number=order.salon.tax_number, # or "1234567891"
    #     invoice_date=order.date_created.strftime("%Y-%m-%d %H:%M"),
    #     total_amount=order.total, # or 100.0, 100.00, "100.0", "100.00"
    #     tax_amount=order.vat_amount, # or 15.0, 15.00, "15.0", "15.00"
    # )
    # base_tlv = fatoora_obj.base64
#---------------------------------------------------------------------------------------------------------------------------------------------
    total_no_vat = Decimal(purchase.total) - Decimal(purchase.vat_amount)
    total_no_vat_no_discount = total_no_vat + Decimal(purchase.discount)
    # template_path='orders/invoice.html'
    # cashier_name = request.user.first_name +" "+ request.user.last_name
    context={
        'purchase':purchase,
        'total_no_vat':total_no_vat,
        'total_no_vat_no_discount':total_no_vat_no_discount,
        'link': request.build_absolute_uri(),
        'provider_name': purchase.provider.name,
        # 'base_tlv':base_tlv,
        }
    return render(request,'purchases/invoice.html',context)


@login_required(login_url='/members/login_user')
@xframe_options_exempt
def print_day_commission_report(request,pk):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    day_report = DaysReport.objects.filter(branch=user_branch).get(id=pk)
    shift = Shift.objects.filter(branch=user_branch).get(start_at = day_report.shift_start_at,end_at= day_report.shift_end_at)
    start_shift_datetime = day_report.shift_start_at
    day = start_shift_datetime.strftime("%A")
    end_shift_datetime = day_report.shift_end_at


    commissions = CommissionArchive.objects.values("employee").filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime )).annotate(paid_value=Sum("paid_amount"),remaining_value=Sum("remaining"))
    # target_commissions = TargetCommissionArchive.objects.values("employee").filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime )).annotate(paid_value=Sum("paid_amount"),remaining_value=Sum("remaining"),total_commission_amount=Sum('commission_amount'))
    orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).order_by("date_created")

    employees_have_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).values("employee").distinct()
    employee_have_orders_ids = []
    for emp in employees_have_orders:
        employee_have_orders_ids.append(emp['employee'])
    employees = Employee.objects.filter(branch=user_branch).filter(id__in=employee_have_orders_ids)
    totals = Order.objects.values("employee").filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).annotate(total_cash=Sum(Case(When(payment_method="cash",then=F("total_ex_vat") - F("tips")),default=0,output_field=FloatField())),total_online=Sum(Case(When(payment_method="online",then=F("total_ex_vat") - F("tips")),default=0,output_field=FloatField())),total_online_tips=Sum(Case(When(tips_payment_method="online",then=F("tips")),default=0,output_field=FloatField())),total_cash_tips=Sum(Case(When(tips_payment_method="cash",then=F("tips")),default=0,output_field=FloatField()))).annotate(total_amount=Sum(F("total_ex_vat")),total_commissions=Sum(F("employee_commission")),total_invoices=Count("id"),total_tips=Sum("tips"),total_vat=Sum("vat_amount"))
    total_day_commissions = CommissionArchive.objects.values("employee").filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime)).annotate(total_amount=Sum('commission_amount'))
    total_income_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(F("total_ex_vat") + F("vat_amount"),output_field=FloatField())).get('sum')
    # total_income_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("tips")).get('sum')
    total_income = total_income_orders
    cash_total_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(Case(When(payment_method="cash",then=F("total_ex_vat") - F('tips')),default=0,output_field=FloatField()))).get('sum')
    cash_total_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(Case(When(tips_payment_method="cash",then=F("tips")),default=0,output_field=FloatField()))).get('sum')
    if cash_total_tips is None:
        cash_total_tips = 0
    cash_total_amount = cash_total_orders + cash_total_tips
    online_total_orders = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(Case(When(payment_method="online",then=F("total_ex_vat") - F('tips')),default=0,output_field=FloatField()))).get('sum')
    online_total_tips = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum(Case(When(tips_payment_method="online",then=F("tips")),default=0,output_field=FloatField()))).get('sum')
    if online_total_tips is None:
        online_total_tips = 0
    online_total_amount = online_total_orders + online_total_tips
    total_vat = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("vat_amount")).get('sum')
    if total_income:
        income_without_vat = Decimal(total_income) - Decimal(total_vat)
    else:
        income_without_vat = 0
    total_commissions = CommissionArchive.objects.filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("commission_amount")).get('sum')
    total_purchases_amount = Purchase.objects.filter(branch=user_branch).filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("total")).get('sum')
    total_incidental_purchases_amount = IncidentalPurchase.objects.filter(branch=user_branch).filter(date_created__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("total")).get('sum')
    total_paid_commissions = CommissionArchive.objects.filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("paid_amount")).get('sum')
    total_remaining_commissions = CommissionArchive.objects.filter(branch=user_branch).filter(date__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("remaining")).get('sum')
    # cashier_cash = request.user.cashier_cash
    # cashier = CustomUser.objects.filter(groups__name="cashier").filter(branch = user_branch).first()
    cashier = request.user
    # cashier_cash = cashier.cashier_cash
    cashier_cash_progress = CashierCashProgress.objects.get(shift=shift)
    cashier_cash = cashier_cash_progress.current_cash_amount
    cashier_name = cashier.first_name +" "+ cashier.last_name

    # template_path='commissions/report.html'

    if total_purchases_amount is None:
        total_purchases_amount=0
    if total_incidental_purchases_amount is None:
        total_incidental_purchases_amount=0
    branch_manager = Employee.objects.filter(branch=user_branch).filter(position="branch manager").first()
    branch_manager_commission =0
    if branch_manager:
        branch_manager_commission = CommissionArchive.objects.filter(branch=user_branch).filter(employee=branch_manager).filter(date__range=(start_shift_datetime,end_shift_datetime)).aggregate(sum=Sum("commission_amount")).get('sum')
        if branch_manager_commission is None:
            branch_manager_commission =0

    context={
        'employees':employees,
        'orders': orders,
        'totals':totals,
        'commissions':commissions,
        # 'target_commissions':target_commissions,
        'start_shift_datetime':start_shift_datetime,
        'end_shift_datetime':end_shift_datetime,
        'day':_(day),
        'total_income':total_income,
        'cash_total_amount':cash_total_amount,
        'online_total_amount':online_total_amount,
        'total_vat':total_vat,
        'income_without_vat':income_without_vat,
        'total_commissions':total_commissions,
        'total_paid_commissions':total_paid_commissions,
        'total_remaining_commissions':total_remaining_commissions,
        'total_purchases_amount':total_purchases_amount,
        'total_incidental_purchases_amount':total_incidental_purchases_amount,
        'cashier_cash':cashier_cash,
        'cashier_name':cashier_name,
        'user':request.user,
        'total_day_commissions':total_day_commissions,
        'branch_manager_commission':branch_manager_commission,
    }
    return render(request,'commissions/report.html',context)
    # response = HttpResponse(content_type='application/pdf')
    # response['Content-Disposition'] = 'filename="commission_report"' #open only
    # # response['Content-Disposition'] = 'attachment; filename="invoice-'+str(order.id)+'.pdf"' #download file
    # template=get_template(template_path)
    # html=template.render(context)
    # httpConfig.save_keys('nosslcheck', True)
    # pisa_status = pisa.CreatePDF(html, dest=response, encoding='UTF-8')

    # if pisa_status.err:
    #     return HttpResponse('errors'+html)
    # return response


# this is not completed we need to add date filter
@xframe_options_exempt
def print_sales_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    now = datetime.now()

    # Get first and last shift
    first_shift = Shift.objects.filter(branch=user_branch).order_by('start_at').first()
    last_shift = Shift.objects.filter(branch=user_branch).order_by('-start_at').first()


    # ---------------------------
    # FROM SHIFT
    # ---------------------------
    from_shift_id = request.GET.get('from_shift')

    if from_shift_id:
        # User selected a shift
        try:
            from_shift = Shift.objects.get(branch=user_branch, id=from_shift_id)
        except Shift.DoesNotExist:
            from_shift = first_shift
    else:
        # No filter → use first shift
        from_shift = first_shift

    # ---------------------------
    # TO SHIFT
    # ---------------------------
    to_shift_id = request.GET.get('to_shift')

    if to_shift_id:
        # User selected a shift
        try:
            to_shift_obj = Shift.objects.get(branch=user_branch, id=to_shift_id)
            to_shift_date = to_shift_obj.end_at or now
        except Shift.DoesNotExist:
            to_shift_date = last_shift.end_at or now
    else:
        # No filter → use last shift
        to_shift_date = last_shift.end_at or now

    # ---------------------------
    # ORDERS
    # ---------------------------
    orders = Order.objects.filter(
        branch=user_branch
    ).exclude(
        status="deleted"
    ).filter(
        date_created__range=[from_shift.start_at, to_shift_date]
    ).order_by('-id')

    context = {
        'orders': orders,
        'invoices_count': orders.count(),
        'total_vat': orders.aggregate(sum=Sum('vat_amount'))['sum'],
        'total_discount': orders.aggregate(sum=Sum('discount'))['sum'],
        'total_commissions': orders.aggregate(sum=Sum('employee_commission'))['sum'],
        'total_sales': orders.aggregate(sum=Sum('total'))['sum'],
        'total_profit': orders.aggregate(sum=Sum('profit'))['sum'],
        'total_cash': orders.filter(payment_method="cash").aggregate(sum=Sum('total'))['sum'],
        'total_credit': orders.filter(payment_method="online").aggregate(sum=Sum('total'))['sum'],
        'from_shift': from_shift.start_at,
        'to_shift': to_shift_date,
        'now': now,
        'salon': Salon.objects.get(id=request.session['salon']),
        'branch': user_branch,
    }

    return render(request, 'pdf_prints/print_sales_report.html', context)





@xframe_options_exempt
def print_purchases_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    first_shift = Shift.objects.filter(branch=user_branch).first()
    now = datetime.now()
    if request.GET.get('from_shift')=="nothing" :
        from_shift = first_shift
    else:
        from_shift = Shift.objects.filter(branch=user_branch).get(id=request.GET.get('from_shift'))


    if request.GET.get('to_shift')=="nothing":
        to_shift = now
    else:
        to_shift = Shift.objects.filter(branch=user_branch).get(id=request.GET.get('to_shift'))
        to_shift = to_shift.end_at



    purchases = Purchase.objects.filter(branch=user_branch).filter(date_created__range=[from_shift.start_at,to_shift]).order_by('-id')
    invoices_count = Purchase.objects.filter(branch=user_branch).filter(date_created__range=[from_shift.start_at,to_shift]).aggregate(count = Count('id')).get('count')
    total_vat = Purchase.objects.filter(branch=user_branch).filter(date_created__range=[from_shift.start_at,to_shift]).aggregate(sum = Sum('vat_amount')).get('sum')
    total_discount = Purchase.objects.filter(branch=user_branch).filter(date_created__range=[from_shift.start_at,to_shift]).aggregate(sum = Sum('discount')).get('sum')
    total_purchases = Purchase.objects.filter(branch=user_branch).filter(date_created__range=[from_shift.start_at,to_shift]).aggregate(sum = Sum('total')).get('sum')
    context = {
        'purchases':purchases,
        'invoices_count':invoices_count,
        'total_vat':total_vat,
        'total_discount':total_discount,
        'total_purchases':total_purchases,
        'from_shift':from_shift.start_at,
        'to_shift':to_shift,
        'now':now,
        'salon': Salon.objects.get(id=request.session['salon']),
        'branch': Branch.objects.get(id=request.session['branch_id'])
        # 'shifts':shifts,
    }
    return render(request, 'pdf_prints/print_purchases_report.html', context)

# def excel_sales_report(request):
#     response = HttpResponse(content_type='text/csv')
#     response['Content-Disposition'] = 'attachment; filename="orders.csv"'

#     writer = csv.writer(response)

#     writer.writerow('title')
#     writer.writerow(['id', 'vat'])

#     orders = Order.objects.filter(branch=request.session['branch_id']).values_list('id','vat_amount')
#     for order in orders:
#         writer.writerow(order)

#     return response


def fill_customers(request):
    pass

@allowed_users(allowed_roles=['salon manager'],allowed_perm='deductions_and_advances_report')
def advances_deductions_report(request):
    user_branch=request.session['branch_id']
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    employees = Employee.objects.filter(branch=user_branch)
    if request.method == "POST":
        from_shift = Shift.objects.get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.get(id=request.POST.get('to_shift'))
        if to_shift.end_at is None:
            to_shift_end = datetime.now()
        else:
            to_shift_end = to_shift.end_at

        employee = Employee.objects.get(id=request.POST.get("employee"))
        employee_credits = EmployeeCredit.objects.filter(branch=user_branch).filter(date__year__range=[from_shift.start_at.year,to_shift_end.year]).filter(employee=employee).filter(Q(reckoning__isnull=False) | Q(deduction__isnull=False) | Q(advance__isnull=False)).order_by('date')

        foot_total_creditor = EmployeeCredit.objects.filter(branch=user_branch).filter(date__year__range=[from_shift.start_at.year,to_shift_end.year]).filter(employee=employee).filter(Q(reckoning__isnull=False) | Q(deduction__isnull=False) | Q(advance__isnull=False)).aggregate(sum=Sum("advances_and_deductions")).get("sum")
        foot_total_debitor = EmployeeCredit.objects.filter(branch=user_branch).filter(date__year__range=[from_shift.start_at.year,to_shift_end.year]).filter(employee=employee).filter(Q(reckoning__isnull=False) | Q(deduction__isnull=False) | Q(advance__isnull=False)).aggregate(sum=Sum("debitor")).get("sum")

        context={
            'shifts':shifts,
            'employees':employees,
            'selected_employee': employee,
            'selected_from_shift': from_shift,
            'selected_to_shift': to_shift,
            'employee_credits': employee_credits,
            'foot_total_creditor': foot_total_creditor,
            'foot_total_debitor': foot_total_debitor,
        }
        return render(request,'reports/advances_deductions_report.html',context)
    context={
        'shifts':shifts,
        'employees':employees,
    }
    return render(request,'reports/advances_deductions_report.html',context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'],allowed_perm='services_report')
def services_report(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])

    services_qs = (
        Service.objects
        .filter(branch=user_branch)
        .annotate(
            total_sum=Sum(
                F('orderservice__sale_price') * F('orderservice__quantity'),
                output_field=models.FloatField()
            ),
            count=Count('orderservice__service_id')
        )
        .order_by('-total_sum')
    )

    paginator = Paginator(services_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'services': page_obj.object_list,
    }
    return render(request, 'reports/services_report.html', context)




@allowed_users(allowed_roles=['salon manager'])
def manage_permissions(request):
    perms = GlobalPermission.objects.order_by("id")
    branch = Branch.objects.get(id=request.session['branch_id'])
    cashier = CustomUser.objects.filter(branch_ids__contains=branch.id).filter(user_salon_id=request.session["salon"]).filter(groups__name__in=["cashier"]).first()
    cashier_perms = [(x.id, x.name) for x in GlobalPermission.objects.filter(user=cashier)]
    print('cashier perms are:', cashier_perms)
    context={
        'perms':perms,
        'cashier':cashier,
        'cashier_perms':cashier_perms,
    }
    return render(request,'permissions/manage.html',context)

@allowed_users(allowed_roles=['salon manager'])
@transaction.atomic
def update_permissions(request):
    branch = Branch.objects.get(id=request.session['branch_id'])
    cashier = CustomUser.objects.filter(branch_ids__contains=branch.id).filter(user_salon_id=request.session["salon"]).filter(groups__name__in=["cashier"]).first()
    permissions = request.POST.getlist('permissions[]')
    cashier.user_permissions.clear()
    for permission in permissions:
        p = GlobalPermission.objects.get(id=permission)
        cashier.user_permissions.add(p)
    messages.success(request, _("cashier permissions updated successfully"))
    return redirect("manage_permissions")

@transaction.atomic
def assign_permissions(request):
    salon = Salon.objects.get(id=request.session['salon'])
    # branch = Branch.objects.get(id=request.session['branch_id'])
    cashiers = CustomUser.objects.filter(user_salon=salon).filter(groups__name__in=["cashier"])
    permissions = GlobalPermission.objects.filter(content_type_id=124)
    for cashier in cashiers:
        for perm in permissions:
            cashier.user_permissions.add(perm)
    return HttpResponse('ok')

@allowed_users(allowed_roles=['salon manager'])
def profit_loss(request):
    branch = Branch.objects.get(id=request.session['branch_id'])
    all_shifts = Shift.objects.filter(branch=branch).filter(end_at__isnull=False).order_by('-id')
    shifts = Shift.objects.filter(branch=branch).order_by('-id')[:25]
    shifts_count = Shift.objects.filter(branch=branch).count()
    data = []
    shift_end = datetime.now()
    # post start
    if request.method == "POST":
        from_shift = Shift.objects.filter(branch=branch).get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.filter(branch=branch).get(id=request.POST.get('to_shift'))

        shifts_count = Shift.objects.filter(branch=branch).filter(id__gte=from_shift.id).filter(id__lte=to_shift.id).count()

        if to_shift.end_at is None:
            to_shift_date = datetime.now()
        else:
            to_shift_date = to_shift.end_at
        selected_from_shift = Shift.objects.filter(branch=branch).get(id=request.POST.get('from_shift'))
        selected_to_shift = Shift.objects.filter(branch=branch).get(id=request.POST.get('to_shift'))
        shifts = Shift.objects.filter(branch=branch).filter(pk__range=(from_shift.id,to_shift.id))
        #footer

        foot_total_invoices = Order.objects.filter(branch=branch).exclude(status="deleted").filter(date_created__range=(from_shift.start_at,to_shift_date)).count()
        foot_total_cash = Order.objects.filter(branch=branch).exclude(status="deleted").filter(payment_method = "cash").filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_credit = Order.objects.filter(branch=branch).exclude(status="deleted").filter(payment_method = "online").filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_sales = foot_total_cash + foot_total_credit
        foot_total_incidental_purchases = IncidentalPurchase.objects.filter(branch=branch).filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_purchases = Purchase.objects.filter(branch=branch).filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_general_expenses = GeneralExpense.objects.filter(branch=branch).filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_expenses = foot_total_incidental_purchases + foot_total_purchases + foot_total_general_expenses
        foot_total_paid_commissions = Commission.objects.filter(branch=branch).filter(date__range=(from_shift.start_at,to_shift_date)).aggregate(sum=Sum('paid_amount')).get('sum') or 0
        foot_total_remaining_commissions = Commission.objects.filter(branch=branch).filter(date__range=(from_shift.start_at,to_shift_date)).aggregate(sum=Sum('remaining')).get('sum') or 0
        foot_total_commissions = foot_total_paid_commissions + foot_total_remaining_commissions

        #end footer
        for shift in shifts:
            if shift.end_at is not None:
                shift_end = shift.end_at
            total_invoices = Order.objects.filter(branch=branch).exclude(status="deleted").filter(shift=shift).count()
            # foot_total_invoices = Order.objects.filter(branch=branch).exclude(status="deleted").count()

            total_cash = Order.objects.filter(branch=branch).exclude(status="deleted").filter(shift=shift).filter(payment_method = "cash").aggregate(sum = Sum('total')).get('sum') or 0
            # foot_total_cash = Order.objects.filter(branch=branch).exclude(status="deleted").filter(payment_method = "cash").aggregate(sum = Sum('total')).get('sum') or 0

            total_credit = Order.objects.filter(branch=branch).exclude(status="deleted").filter(shift=shift).filter(payment_method = "online").aggregate(sum = Sum('total')).get('sum') or 0
            # foot_total_credit = Order.objects.filter(branch=branch).exclude(status="deleted").filter(payment_method = "online").aggregate(sum = Sum('total')).get('sum') or 0

            total_sales = total_cash + total_credit
            # foot_total_sales = foot_total_cash + foot_total_credit

            total_incidental_purchases = IncidentalPurchase.objects.filter(branch=branch).filter(date_created__range=(shift.start_at,shift_end)).aggregate(sum = Sum('total')).get('sum') or 0
            # foot_total_incidental_purchases = IncidentalPurchase.objects.filter(branch=branch).aggregate(sum = Sum('total')).get('sum') or 0

            total_purchases = Purchase.objects.filter(branch=branch).filter(date_created__range=(shift.start_at,shift_end)).aggregate(sum = Sum('total')).get('sum') or 0
            # foot_total_purchases = Purchase.objects.filter(branch=branch).aggregate(sum = Sum('total')).get('sum') or 0

            total_general_expenses = GeneralExpense.objects.filter(branch=branch).filter(date_created__range=(shift.start_at,shift_end)).aggregate(sum = Sum('total')).get('sum') or 0
            # foot_total_general_expenses = GeneralExpense.objects.filter(branch=branch).aggregate(sum = Sum('total')).get('sum') or 0

            total_expenses = total_incidental_purchases + total_purchases + total_general_expenses
            # foot_total_expenses = foot_total_incidental_purchases + foot_total_purchases + foot_total_general_expenses

            total_paid_commissions = Commission.objects.filter(branch=branch).filter(date__range=(shift.start_at,shift_end)).aggregate(sum=Sum('paid_amount')).get('sum') or 0
            # foot_total_paid_commissions = Commission.objects.filter(branch=branch).aggregate(sum=Sum('paid_amount')).get('sum') or 0

            total_remaining_commissions = Commission.objects.filter(branch=branch).filter(date__range=(shift.start_at,shift_end)).aggregate(sum=Sum('remaining')).get('sum') or 0
            # foot_total_remaining_commissions = Commission.objects.filter(branch=branch).aggregate(sum=Sum('remaining')).get('sum') or 0

            total_commissions = total_paid_commissions + total_remaining_commissions
            # foot_total_commissions = foot_total_paid_commissions + foot_total_remaining_commissions


            employees = Employee.objects.filter(branch=branch).filter(deal_type__in=["salary and commission","only salary"]).filter(status="active")
            total_salary = employees.aggregate(sum = Sum('salary')).get('sum')

            salary_per_day = total_salary / 30 if total_salary else 0
            foot_salary_per_day = total_salary / 30 * shifts_count if total_salary else 0

            total_wages = total_commissions + salary_per_day
            foot_total_wages = foot_total_commissions + foot_salary_per_day

            net_profit = total_sales - total_expenses - total_wages
            foot_net_profit = foot_total_sales - foot_total_expenses - foot_total_wages

            data.append({
            'date': shift.start_at,
            'total_invoices': total_invoices,
            'total_cash': total_cash,
            'total_credit': total_credit,
            'total_sales': total_sales,
            'total_incidental_purchases': total_incidental_purchases,
            'total_purchases': total_purchases,
            'total_general_expenses': total_general_expenses,
            'total_expenses': total_expenses,
            'total_paid_commissions': total_paid_commissions,
            'total_remaining_commissions': total_remaining_commissions,
            'total_commissions': total_commissions,
            'salary_per_day': salary_per_day,
            'total_wages': total_wages,
            'net_profit': net_profit,
            })
        context = {
        'data':data,
        'foot_total_invoices': foot_total_invoices,
        'foot_total_cash': foot_total_cash,
        'foot_total_credit': foot_total_credit,
        'foot_total_sales': foot_total_sales,
        'foot_total_incidental_purchases': foot_total_incidental_purchases,
        'foot_total_purchases': foot_total_purchases,
        'foot_total_general_expenses': foot_total_general_expenses,
        'foot_total_expenses': foot_total_expenses,
        'foot_total_paid_commissions': foot_total_paid_commissions,
        'foot_total_remaining_commissions': foot_total_remaining_commissions,
        'foot_total_commissions': foot_total_commissions,
        'foot_salary_per_day': foot_salary_per_day,
        'foot_total_wages': foot_total_wages,
        'foot_net_profit': foot_net_profit,
        'selected_from_shift': selected_from_shift,
        'selected_to_shift':selected_to_shift,
        'shifts':all_shifts
        }
        return render(request,'reports/profit_and_loss_report.html',context)

    # post end
    for shift in shifts:
        if shift.end_at is not None:
            shift_end = shift.end_at
        total_invoices = Order.objects.filter(branch=branch).exclude(status="deleted").filter(shift=shift).count()
        foot_total_invoices = Order.objects.filter(branch=branch).exclude(status="deleted").count()

        total_cash = Order.objects.filter(branch=branch).exclude(status="deleted").filter(shift=shift).filter(payment_method = "cash").aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_cash = Order.objects.filter(branch=branch).exclude(status="deleted").filter(payment_method = "cash").aggregate(sum = Sum('total')).get('sum') or 0

        total_credit = Order.objects.filter(branch=branch).exclude(status="deleted").filter(shift=shift).filter(payment_method = "online").aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_credit = Order.objects.filter(branch=branch).exclude(status="deleted").filter(payment_method = "online").aggregate(sum = Sum('total')).get('sum') or 0

        total_sales = total_cash + total_credit
        foot_total_sales = foot_total_cash + foot_total_credit

        total_incidental_purchases = IncidentalPurchase.objects.filter(branch=branch).filter(date_created__range=(shift.start_at,shift_end)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_incidental_purchases = IncidentalPurchase.objects.filter(branch=branch).aggregate(sum = Sum('total')).get('sum') or 0

        total_purchases = Purchase.objects.filter(branch=branch).filter(date_created__range=(shift.start_at,shift_end)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_purchases = Purchase.objects.filter(branch=branch).aggregate(sum = Sum('total')).get('sum') or 0

        total_general_expenses = GeneralExpense.objects.filter(branch=branch).filter(date_created__range=(shift.start_at,shift_end)).aggregate(sum = Sum('total')).get('sum') or 0
        foot_total_general_expenses = GeneralExpense.objects.filter(branch=branch).aggregate(sum = Sum('total')).get('sum') or 0

        total_expenses = total_incidental_purchases + total_purchases + total_general_expenses
        foot_total_expenses = foot_total_incidental_purchases + foot_total_purchases + foot_total_general_expenses

        total_paid_commissions = Commission.objects.filter(branch=branch).filter(date__range=(shift.start_at,shift_end)).aggregate(sum=Sum('paid_amount')).get('sum') or 0
        foot_total_paid_commissions = Commission.objects.filter(branch=branch).aggregate(sum=Sum('paid_amount')).get('sum') or 0

        total_remaining_commissions = Commission.objects.filter(branch=branch).filter(date__range=(shift.start_at,shift_end)).aggregate(sum=Sum('remaining')).get('sum') or 0
        foot_total_remaining_commissions = Commission.objects.filter(branch=branch).aggregate(sum=Sum('remaining')).get('sum') or 0

        total_commissions = total_paid_commissions + total_remaining_commissions
        foot_total_commissions = foot_total_paid_commissions + foot_total_remaining_commissions


        # employees = Employee.objects.filter(branch=branch).filter(salary__isnull = False).filter(status="active")
        employees = Employee.objects.filter(branch=branch).filter(deal_type__in=["salary and commission","only salary"]).filter(status="active")
        # employees = Employee.objects.filter(branch=branch)filter(Q(deal_type__iexact="salary and commission") | Q(deal_type__iexact="only salary")).filter(status="active")
        total_salary = employees.aggregate(sum = Sum('salary')).get('sum')

        salary_per_day = total_salary / 30 if total_salary else 0
        foot_salary_per_day = total_salary / 30 * shifts_count if total_salary else 0

        total_wages = total_commissions + salary_per_day
        foot_total_wages = foot_total_commissions + foot_salary_per_day

        net_profit = total_sales - total_expenses - total_wages
        foot_net_profit = foot_total_sales - foot_total_expenses - foot_total_wages

        data.append({
        'date': shift.start_at,
        'total_invoices': total_invoices,
        'total_cash': total_cash,
        'total_credit': total_credit,
        'total_sales': total_sales,
        'total_incidental_purchases': total_incidental_purchases,
        'total_purchases': total_purchases,
        'total_general_expenses': total_general_expenses,
        'total_expenses': total_expenses,
        'total_paid_commissions': total_paid_commissions,
        'total_remaining_commissions': total_remaining_commissions,
        'total_commissions': total_commissions,
        'salary_per_day': salary_per_day,
        'total_wages': total_wages,
        'net_profit': net_profit,
        })
    context = {
        'data':data,
        'foot_total_invoices': foot_total_invoices,
        'foot_total_cash': foot_total_cash,
        'foot_total_credit': foot_total_credit,
        'foot_total_sales': foot_total_sales,
        'foot_total_incidental_purchases': foot_total_incidental_purchases,
        'foot_total_purchases': foot_total_purchases,
        'foot_total_general_expenses': foot_total_general_expenses,
        'foot_total_expenses': foot_total_expenses,
        'foot_total_paid_commissions': foot_total_paid_commissions,
        'foot_total_remaining_commissions': foot_total_remaining_commissions,
        'foot_total_commissions': foot_total_commissions,
        'foot_salary_per_day': foot_salary_per_day,
        'foot_total_wages': foot_total_wages,
        'foot_net_profit': foot_net_profit,
        'shifts':all_shifts
    }
    return render(request,'reports/profit_and_loss_report.html',context)


@allowed_users(allowed_roles=['salon manager'])
def profit_loss_range(request):
    user_branch = Branch.objects.get(id=request.session['branch_id'])
    shifts = Shift.objects.filter(branch=user_branch).order_by('-id')
    first_shift = Shift.objects.filter(branch=user_branch).first()
    last_shift = Shift.objects.filter(branch=user_branch).last()
    now_date = datetime.now()

    if request.method == "POST":
        from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from_shift'))
        to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to_shift'))

        shifts_count = Shift.objects.filter(branch=user_branch).filter(id__gte=from_shift.id).filter(id__lte=to_shift.id).count()

        if to_shift.end_at is None:
            to_shift_date = datetime.now()
        else:
            to_shift_date = to_shift.end_at
        selected_from_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('from_shift'))
        selected_to_shift = Shift.objects.filter(branch=user_branch).get(id=request.POST.get('to_shift'))

        total_cash = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(from_shift.start_at,to_shift_date)).filter(payment_method = "cash").aggregate(sum = Sum('total')).get('sum') or 0
        total_credit = Order.objects.filter(branch=user_branch).exclude(status="deleted").filter(date_created__range=(from_shift.start_at,to_shift_date)).filter(payment_method = "online").aggregate(sum = Sum('total')).get('sum') or 0
        total_sales = total_cash + total_credit

        total_incidental_purchases = IncidentalPurchase.objects.filter(branch=user_branch).filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        total_purchases = Purchase.objects.filter(branch=user_branch).filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        total_general_expenses = GeneralExpense.objects.filter(branch=user_branch).filter(date_created__range=(from_shift.start_at,to_shift_date)).aggregate(sum = Sum('total')).get('sum') or 0
        total_expenses = total_incidental_purchases + total_purchases + total_general_expenses

        employees = Employee.objects.filter(branch=user_branch).filter(deal_type__in=["salary and commission","only salary"]).filter(status="active")
        total_salary = employees.aggregate(sum = Sum('salary')).get('sum')

        salary_per_day = total_salary / 30 if total_salary else 0
        final_salary = salary_per_day * shifts_count

        total_paid_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(from_shift.start_at,to_shift_date)).aggregate(sum=Sum('paid_amount')).get('sum') or 0
        total_remaining_commissions = Commission.objects.filter(branch=user_branch).filter(date__range=(from_shift.start_at,to_shift_date)).aggregate(sum=Sum('remaining')).get('sum') or 0
        total_commissions = total_paid_commissions + total_remaining_commissions

        total_wages = final_salary + total_commissions

        net_profit = total_sales - total_expenses - total_wages

        context = {
            'shifts': shifts,
            'now_date':now_date,
            'selected_from_shift': selected_from_shift,
            'selected_to_shift': selected_to_shift,
            'total_cash':total_cash,
            'total_credit':total_credit,
            'total_sales':total_sales,
            'total_incidental_purchases':total_incidental_purchases,
            'total_purchases':total_purchases,
            'total_general_expenses':total_general_expenses,
            'total_expenses':total_expenses,
            'final_salary':final_salary,
            'total_commissions':total_commissions,
            'total_wages':total_wages,
            'net_profit':net_profit,
        }
        return render(request, 'reports/profit_and_loss_date.html',context)
    else:
        context = {
            'shifts': shifts,
            'first_shift': first_shift,
            'last_shift': last_shift
        }
        return render(request, 'reports/profit_and_loss_date.html', context)


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def salon_update(request):
    salon = request.tenant
    branch_id = request.session.get("branch_id")
    branch = get_object_or_404(Branch, id=branch_id)

    if request.method == "POST":
        with schema_context("public"):
            salon_form = SalonUpdateForm(request.POST, request.FILES, instance=salon, prefix="salon")
        branch_form = BranchUpdateForm(request.POST, instance=branch, prefix="branch")

        if salon_form.is_valid() and branch_form.is_valid():
            with schema_context("public"):
                salon_form.save()
            branch_form.save()
            messages.success(request, _("Profile information updated successfully."))
            return redirect("salon_update_data")
    else:
        with schema_context("public"):
            salon_form = SalonUpdateForm(instance=salon, prefix="salon")
        branch_form = BranchUpdateForm(instance=branch, prefix="branch")

    return render(
        request,
        "salon/salon_update.html",
        {
            "salon_form": salon_form,
            "branch_form": branch_form,
            "branch": branch,
        },
    )


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'])
def branch_update(request):
    return redirect("salon_update_data")


