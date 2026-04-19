import datetime

from hashlib import new
from time import time
from webbrowser import get
from main.models import Service,Customer
from django.db.models import Sum
from bookings.models import BookingShifts, Bookings,EmployeeSchedules
from main.models import Branch
from members.models import CustomUser
from django.utils.translation import ugettext as _
from django.core.exceptions import ObjectDoesNotExist
# method to create time slots
def time_slots(start_time, end_time,intervel,request,duration):
    current_time = datetime.datetime.now()
    booked_slots = getBlockedSlotes(request)
    s = start_time
    e = end_time
    while s <= e:
        flag = False
        minutes_add = 0    
        
        
        flag = is_available_slot(current_time,booked_slots,s,duration)
        
        # for k, v in booked_slots.items():
        #     if(str(k)==str(s.strftime("%H:%M:%S"))) or (k <= s.time() < v):
        #         flag = True
        #         end = datetime.datetime.strptime(str(v),'%H:%M:%S')
        #         start = datetime.datetime.strptime(str(k),'%H:%M:%S')
        #         minutes_add = int(((end - start).seconds)/60)
                
                
        if flag==True:
            yield s
            s = s + datetime.timedelta(minutes=intervel)
        else:
            s = s + datetime.timedelta(minutes=intervel)        

def is_available_slot(current_time, booked_slots, slot_time,duration):
    # Convert slot time to datetime object if needed
    if not isinstance(slot_time, datetime.datetime):
        slot_time = datetime.datetime.strptime(slot_time, "%H:%M:%S")

    # Check if slot starts before current time
    if slot_time < current_time:
        return False

    # Check for overlap with booked slots
    for start, end in booked_slots.items():
        if (slot_time.time() >= start and slot_time.time() < end) or ((slot_time + datetime.timedelta(minutes=duration)).time() > start and (slot_time + datetime.timedelta(minutes=duration)).time() <= end):
            return False

    return True


# method to get exact schedule times             
def create_slots(start,end,duration,request):
    booking_date = datetime.datetime.strptime(request.session.get('booking_date'), "%Y-%m-%d").date()
    if (start.strftime("%p")=='PM' and end.strftime("%p")=='AM') or (start.strftime("%p")=='AM' and end.strftime("%p")=='AM'):
        if (str(booking_date)==str(datetime.date.today())) and (datetime.datetime.now().time() > start):
            now = datetime.datetime.now().replace(second=0)
            left = 5-(now.minute%5)
            start = now + datetime.timedelta(minutes=left) if left != 5 else now            
            s = (datetime.datetime.combine(datetime.date.today(), start.time()))
            e = (datetime.datetime.combine(datetime.date.today()+ datetime.timedelta(days=1), end))- datetime.timedelta(minutes=duration)
        else:
            s = (datetime.datetime.combine(datetime.date.today(), start))
            e = (datetime.datetime.combine(datetime.date.today()+ datetime.timedelta(days=1), end))- datetime.timedelta(minutes=duration)
    elif start.strftime("%p")=='PM' and end.strftime("%p")=='PM' :
        if (str(booking_date)==str(datetime.date.today())) and (datetime.datetime.now().time() > start):
            now = datetime.datetime.now()
            left = 5-(now.minute%5)
            start = now + datetime.timedelta(minutes=left) if left != 5 else now            
            s = (datetime.datetime.combine(datetime.date.today(), start.time()))
            e = (datetime.datetime.combine(datetime.date.today()+ datetime.timedelta(days=0), end))- datetime.timedelta(minutes=duration)
        else:
            s = (datetime.datetime.combine(datetime.date.today(), start))
            e = (datetime.datetime.combine(datetime.date.today()+ datetime.timedelta(days=0), end))- datetime.timedelta(minutes=duration)
    elif start.strftime("%p")=='AM' and end.strftime("%p")=='PM' :
        if (str(booking_date)==str(datetime.date.today())) and (datetime.datetime.now().time() > start):
            now = datetime.datetime.now()
            left = 5-(now.minute%5)
            start = now + datetime.timedelta(minutes=left) if left != 5 else now            
            s = (datetime.datetime.combine(datetime.date.today(), start.time()))
            e = (datetime.datetime.combine(datetime.date.today(), end))- datetime.timedelta(minutes=duration)
        else:
            s = (datetime.datetime.combine(datetime.date.today(), start))
            e = (datetime.datetime.combine(datetime.date.today(), end))- datetime.timedelta(minutes=duration)
    else:
        s = (datetime.datetime.combine(datetime.date.today(), start))
        e = (datetime.datetime.combine(datetime.date.today(), end))- datetime.timedelta(minutes=duration)
    slots = list(time_slots(s,e,5,request,duration))
    return slots  
    
# method to get total service duration 
def sumOfServiceDuration(service_ids):
    return Service.objects.filter(id__in=service_ids).aggregate(sum=Sum('duration')).get('sum')

# method to get shift of the branch
def getShift(booking_date,booking_branch):
    try:
        return list(BookingShifts.objects.values_list('id','shift_start', 'shift_end')
        .filter(branch=Branch.objects.get(id=booking_branch))
        .get(week_day=datetime.datetime.strptime(booking_date, '%Y-%m-%d').strftime('%A').lower()))
    except ObjectDoesNotExist:
            return list([]) 
    

# method to get already booking times
def getBlockedSlotes(request):
    rows = EmployeeSchedules.objects.values('schedule_start','schedule_end').filter(appointment_date=request.session.get('booking_date')).filter(branch_id=request.session.get('booking_branch')).filter(employee_id=request.session.get('booking_employee'))
    schedules = {}
    for row in rows:
        schedules[row['schedule_start']] = row['schedule_end']
    return schedules     

# delete sessions
def removeSessions(request):
    if "booking_slot" in request.session.keys():
        del request.session['booking_slot']
    if "booking_salon" in request.session.keys():
        del request.session['booking_salon']
    if "booking_branch" in request.session.keys():
        del request.session['booking_branch']
    if "booking_services" in request.session.keys():
        del request.session['booking_services']
    if "booking_employee" in request.session.keys():
        del request.session['booking_employee']
    if "booking_date" in request.session.keys():
        del request.session['booking_date']

# Get branch based on admin or customer
def set_branch(request):
    if "branch" in request.session.keys():
        request.session['booking_branch'] = request.session.get('branch')
        request.session['booking_salon'] = request.session.get('salon')
        
def booking_customer(request):
    if "branch" in request.session.keys():
        return Customer.objects.get(id=request.POST.get('customer'))
    else:
        return check_customer_existance(request.user)

def get_redirect_after_booked(request):
    if "branch" in request.session.keys():
        return 'booking_index'
    else:
        return 'customer_dashboard'        

def validate_registration(request):
    password1 = request.POST['password1'].strip()
    password2 = request.POST['password2'].strip()
    data_bag = dict()
    data_bag["flag"] = True
    data_bag["msg"] = ''
    if (request.POST['phone'].strip().isnumeric() == False) or (len(request.POST['phone'].strip()) < 10):
        data_bag["flag"] = False
        data_bag["msg"] = _('phone number is wrong')        
    if (password1 and password2) and (password1 != password2):
        data_bag["flag"] = False
        data_bag["msg"] = _('Both passwords should be same')
    if (len(password1) < 6) or  (len(password2) < 6):
        data_bag["flag"] = False
        data_bag["msg"] = _('password length be 6 or more than 6')
    user_existing = CustomUser.objects.filter(phone=request.POST['phone']).count()
    if user_existing > 0:
        data_bag["flag"] = False
        data_bag["msg"] = _('phone is already existing')
    if not request.POST['phone'].strip().startswith('05'):
        data_bag["flag"] = False
        data_bag["msg"] = _('check the phone number format..!')   
    return data_bag 

def connect_customer(request,b_customer):
    if not "branch" in request.session.keys():
        id = request.user.id
        user = CustomUser.objects.get(id=id)
        user_existing = Customer.objects.filter(phone=user.phone).count()
        if user_existing < 1:
            customer = Customer()
            customer.name = user.first_name
            customer.phone = user.phone
            customer.user = user
            customer.save()
            customer.branch.add(Branch.objects.get(id=request.session.get('booking_branch')))
        else:
            customer =  Customer.objects.all().get(phone=user.phone) 
            customer.user = user  
            customer.save()        
            count = Customer.objects.filter(phone=user.phone).filter(branch__in=[request.session.get('booking_branch')]).count()
            if count < 1:
                customer.branch.add(Branch.objects.get(id=request.session.get('booking_branch')))
    if "branch" in request.session.keys():
        count = Customer.objects.filter(phone=b_customer.phone).filter(branch__in=[request.session.get('booking_branch')]).count()
        if count < 1:
            b_customer.branch.add(Branch.objects.get(id=request.session.get('booking_branch')))

# admin panel : booking calendar view
def admin_booking_view_time_slots(start, end):
    if start.strftime("%p")=='PM' and end.strftime("%p")=='AM':
        s = (datetime.datetime.combine(datetime.date.today(), start))
        e = (datetime.datetime.combine(datetime.date.today()+ datetime.timedelta(days=1), end))
    elif start.strftime("%p")=='PM' and end.strftime("%p")=='PM' :
        s = (datetime.datetime.combine(datetime.date.today(), start))
        e = (datetime.datetime.combine(datetime.date.today(), end))
    elif start.strftime("%p")=='AM' and end.strftime("%p")=='PM' :
        s = (datetime.datetime.combine(datetime.date.today(), start))
        e = (datetime.datetime.combine(datetime.date.today(), end))
    elif start.strftime("%p")=='AM' and end.strftime("%p")=='AM' :
        s = (datetime.datetime.combine(datetime.date.today(), start))
        e = (datetime.datetime.combine(datetime.date.today()+ datetime.timedelta(days=1), end))
    t = s
    while t <= e:
        yield t
        t = t + datetime.timedelta(minutes=60)       

# helper method to get schedules based on the time
def get_calendar_schedules(schedule,request):
    today = datetime.datetime.now().date()
    start = schedule.time()
    end =  (schedule + datetime.timedelta(hours=1)).time()
    bookings = Bookings.objects.filter(branch=request.session.get('branch')).filter(schedule_start__gte=start).filter(schedule_start__lt=end).filter(appointment_date=today).filter(status='0')
    return bookings

def check_customer_existance(user):
    try:
        customer = Customer.objects.get(phone=user.phone)
        customer.user = user
        customer.save()
        return customer
    except ObjectDoesNotExist:
        customer = Customer()
        customer.name = user.first_name
        customer.phone = user.phone
        customer.user = user
        customer.save()
        return customer
