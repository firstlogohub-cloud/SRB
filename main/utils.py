from django.utils.translation import get_language_bidi
from datetime import datetime, timedelta,date
from dateutil.relativedelta import *
from collections import deque
from django.db.models import Count, Case, When,FloatField,Sum,Q
from django.db.models.functions import Coalesce
from decimal import Context, Decimal
import calendar
from django.utils.translation import gettext as _


from main.models import Order, Purchase,Branch,IncidentalPurchase



from django.http import HttpResponseForbidden

def check_branch_access(request, obj):
    """
    Validate that the logged-in user is allowed to access this object.
    Works for any model that has a 'branch' or 'salon' field.
    """
    user = request.user

    # Check branch ownership (ManyToMany)
    if hasattr(obj, "branch_id"):
        if obj.branch.id not in user.branch_ids:
            return HttpResponseForbidden("You are not allowed to access this branch's data.")

    # Check salon ownership, if exists
    if hasattr(obj, "salon"):
        if obj.salon != user.salon:
            return HttpResponseForbidden("You are not allowed to access this salon's data 1.")

    return None  # means allowed




def getBaseTemplate():
    context={
        'template':'base-ltr.html'
    }
    if get_language_bidi():
        context={
            'template':'base-rtl.html'
        }
    return context

def getLastSixMonths(no_of_months):
    today = datetime.now()

    deque_months = deque()
    months_names = []

    for i in range(no_of_months + 1):
        curr_date = today + relativedelta(months=-i)
        deque_months.appendleft(curr_date)

        month_name = _(calendar.month_name[curr_date.month])
        months_names.append(month_name)

    return list(deque_months), list(reversed(months_names))



def get_six_months_sales(request,months_list):
    totals_sales =[]
    for date in months_list:
        total_orders = Order.objects.filter(branch=Branch.objects.get(id=request.session.get('branch_id'))).filter(date_created__year = date.year).filter(date_created__month=date.month).aggregate(sum=Sum('total')).get('sum')
        if total_orders is None:
            total_orders="0"
        totals_sales.append(str(total_orders))
    return totals_sales


def get_six_months_purchases(request,months_list):
    totals_purchases =[]
    for date in months_list:
        total_products_purchase = Purchase.objects.filter(branch=Branch.objects.get(id=request.session.get('branch_id'))).filter(date_created__year = date.year).filter(date_created__month=date.month).aggregate(sum=Sum('total')).get('sum')
        if total_products_purchase is None:
            total_products_purchase = 0
        total_incidentals_purchase = IncidentalPurchase.objects.filter(branch=Branch.objects.get(id=request.session.get('branch_id'))).filter(date_created__year = date.year).filter(date_created__month=date.month).aggregate(sum=Sum('total')).get('sum')
        if total_incidentals_purchase is None:
            total_incidentals_purchase = 0
        total_purchase = Decimal(total_products_purchase) + Decimal(total_incidentals_purchase)
        if total_purchase is None:
            total_purchase="0"
        totals_purchases.append(str(total_purchase))
    return totals_purchases    

def get_current_month_sales(request):
    today = datetime.now()
    year = today.year
    month = today.month
    num_days = calendar.monthrange(year, month)[1]
    current_month_days = [date(year, month, day) for day in range(1, num_days+1)]

    totals_sales=[]
    for d in current_month_days:
        total_orders = Order.objects.filter(branch=Branch.objects.get(id=request.session.get('branch_id'))).filter(date_created__year = d.year).filter(date_created__month=d.month).filter(date_created__day=d.day).aggregate(sum=Sum('total')).get('sum')
        if total_orders is None:
            total_orders="0"
        totals_sales.append(str(total_orders))
    return totals_sales


def get_current_month_purchases(request):
    today = datetime.now()
    year = today.year
    month = today.month
    num_days = calendar.monthrange(year, month)[1]
    current_month_days = [date(year, month, day) for day in range(1, num_days+1)]

    totals_purchases =[]
    for d in current_month_days:
        total_products_purchase = Purchase.objects.filter(branch=Branch.objects.get(id=request.session.get('branch_id'))).filter(date_created__year = d.year).filter(date_created__month=d.month).filter(date_created__day=d.day).aggregate(sum=Sum('total')).get('sum')
        if total_products_purchase is None:
            total_products_purchase = 0
        total_incidentals_purchase = IncidentalPurchase.objects.filter(branch=Branch.objects.get(id=request.session.get('branch_id'))).filter(date_created__year = d.year).filter(date_created__month=d.month).filter(date_created__day=d.day).aggregate(sum=Sum('total')).get('sum')
        if total_incidentals_purchase is None:
            total_incidentals_purchase = 0
        total_purchase = Decimal(total_products_purchase) + Decimal(total_incidentals_purchase)
        if total_purchase is None:
            total_purchase="0"
        totals_purchases.append(str(total_purchase))
    return totals_purchases    



def get_current_month_days(request):
    today = datetime.now()
    year = today.year
    month = today.month
    num_days = calendar.monthrange(year, month)[1]
    current_month_days = [day for day in range(1, num_days+1)]
    return current_month_days

# still not finished
def get_hours_of_current_day(request):
    now = datetime.now()
    day = now.day
    month = now.month
    year = now.year

    hours_since_midnight = now.hour
    hours = []

    hours = [x for x in range(hours_since_midnight)]
    print ('hours are: ',hours)
    return hours
    
def get_shift_hours(start_time, end_time,intervel,request):
    s = start_time
    e = end_time
    while s <= e:
        yield s
        s = s + timedelta(minutes=intervel)
 