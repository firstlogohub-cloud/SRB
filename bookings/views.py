from multiprocessing import context
from re import L
from django.shortcuts import render
from django.http import HttpResponse,HttpResponseRedirect
from bookings.models import BookingShifts,EmployeeSchedules,Bookings
from django.contrib import messages
from django.shortcuts import render, redirect
from django.utils.translation import ugettext as _
from django.db import connection
from members.models import CustomUser
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from main.models import Branch,Service,Employee
import datetime
from bookings.utils import *
from tenants.models import Salon
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Sum,Aggregate
from datetime import datetime,timedelta,time,date
from django.contrib.auth.decorators import login_required
import gc
from main.forms import CreateUserForm, CustomerForm
from django.db.models import Q
# Create your views here.
def index(request):

    shift_today = getShift(str(datetime.now().date()),request.session.get('branch_id'))
    if(shift_today):
        slots = list(admin_booking_view_time_slots(shift_today[1],shift_today[2]))
    else:
        slots = None    
    schedules = {}
    if(shift_today):
        for i in range(len(slots)):
            schedules[i] = get_calendar_schedules(slots[i],request)
    context = {
        'employees':Employee.objects.filter(branch=request.session.get('branch_id')).values_list('id','name'),
        'slotes':slots,
        'schedules':schedules,
        'colours': ['#a7def7', '#ffbe69', '#ff9dbc','#6ed6ca','#a7def7','#f8d7da','#d4edda','#fff3cd','#cce5ff']
    }
    return render(request, 'bookings/admin/calendar_view.html', context)

# bookig list    
def booking_list(request):
    if request.method == 'POST':
        if request.POST.get('range'):
            dates = request.POST.get('range', False).split("/")
            new_bookings = Bookings.objects.filter(branch_id=request.session.get('branch_id')).filter(appointment_date__range=(dates[0].strip(), dates[1].strip())).order_by('-id')
            context = {
                'bookings':new_bookings,  
                'dates':  dates[0]+' / '+dates[1]   
            }
        else:
            new_bookings = Bookings.objects.filter(branch_id=request.session.get('branch_id')).filter(appointment_date=date.today()).order_by('-id')
            context = {
                'bookings':new_bookings
            }
        return render(request, 'bookings/admin/index.html', context)
    else:    
        new_bookings = Bookings.objects.filter(branch_id=request.session.get('branch_id')).filter(appointment_date=date.today()).order_by('-id')
        context = {
            'bookings':new_bookings,       
        }
        return render(request, 'bookings/admin/index.html', context)

# method to block slotes from admin
def admin_slotes(request):
    if request.method == 'POST':
        sel_date = request.POST.get('date', False)
        request.session['booking_employee'] = request.POST.get('employee', False)
        request.session['booking_date'] = request.POST.get('date', False)
        request.session['booking_branch'] = request.session.get('branch_id')
        try:
            shift_today = getShift(sel_date,request.session.get('branch_id'))
            if shift_today:
                context={
                    'if_shift': True,
                    'slots':create_slots(shift_today[1],shift_today[2],0,request),
                    'shift_end_at':shift_today[2],
                    'sel_date':sel_date
                }
            else:
                 context={
                    'if_shift': False
                }
        except ObjectDoesNotExist:
            context={
                'if_shift': False
            } 
        return render(request, 'bookings/admin/slotes/slotes.html', context)
    else:
        context = {
            'today': str(date.today()),
            'employees':Employee.objects.values_list('id', 'name').filter(branch_id=request.session.get('branch_id')).filter(status='active')
            }
        return render(request, 'bookings/admin/slotes/date.html',context )

# Method to block slotes from admin
def block_slotes(request):
    if request.method == 'POST':
        slotes = request.POST.getlist('slots')
        sel_date = request.POST.get('sel_date',False)
        if len(slotes) < 2:
            messages.success(request, _("invalid time selected, please selece start and end times"))
            return redirect("admin_booking_slotes")

        shift_today = getShift(sel_date,request.session.get('branch_id'))
        # Blocking employee
        schedule = EmployeeSchedules()
        schedule.schedule_start = slotes[0]
        schedule.schedule_end = slotes[-1]
        schedule.shift_start = shift_today[1] 
        schedule.shift_end = shift_today[2]
        schedule.appointment_date = sel_date
        schedule.branch_id = request.session.get('branch_id')
        schedule.employee_id = request.session.get('booking_employee')
        # schedule.salon_id = request.session.get('salon')
        schedule.is_admin = True
        schedule.save()
        removeSessions(request)
        messages.success(request, _("service added successfully"))
        return redirect("admin_block_slotes")
    else:
        context = {
            'schedules':EmployeeSchedules.objects.filter(is_admin=True).filter(branch_id=request.session.get('branch_id')).order_by('-id'),
            'today':date.today()
            }
        return render(request, 'bookings/admin/slotes/blocked_slotes.html',context)

# option to make booking from admin side
def admin_bookings(request):
    branch = Branch.objects.get(id=request.session.get('branch_id'))
    context={
            'services': Service.objects.filter(branch=branch)
        }
    return render(request, 'bookings/order/service.html', context)
    # return HttpResponse('admin bookings')

def shifts(request):
    context = {
        'shifts':BookingShifts.objects.filter(branch_id=request.session.get('branch_id')).all()
    }
    return render(request, 'bookings/shift/index.html', context)       

# BOOKING : shift of salon
def update(request):
    if request.method == 'POST':
        days = list(dict.fromkeys(request.POST.getlist("day[]")))
        shift_start = request.POST.getlist("shift_start[]")
        shift_end = request.POST.getlist("shift_end[]")
        cursor = connection.cursor()
        branch_id = request.session['branch']
        cursor.execute('DELETE FROM bookings_bookingshifts where branch_id = %s',[branch_id])
        if(len(days)>0):
            for i in range(len(days)):
                booking_shift = BookingShifts()
                booking_shift.week_day = days[i]    
                booking_shift.shift_start = shift_start[i]    
                booking_shift.shift_end = shift_end[i]    
                booking_shift.branch_id = request.session['branch']
                booking_shift.save()                
        messages.success(request, _("Shift updated..!"))
        return redirect("booking_shifts")
    else:
        return redirect("booking_shifts")
@login_required(login_url='/members/login_user')

# customer dashboard
def customer_dashboard(request):
    customer = Customer.objects.get(user_id=request.user.id)
    my_bookings = Bookings.objects.filter(customer_id=customer.id).order_by('-id')
    context = {
        'bookings':my_bookings
    }
    return render(request, 'bookings/dashboard/index.html', context)        

# method for customer registration
def register(request):
    return render(request, 'bookings/register/index.html')       

# BOOKING : register customer
def save_register(request):
    if request.method == "POST":
        response = validate_registration(request)
        if not response['flag']:
            messages.error(request,response['msg'])
            return redirect('register_for_booking')
        password1 = request.POST['password1'].strip()        
        user = CustomUser()
        user.first_name = request.POST['name'].strip()
        user.email = request.POST['phone'].strip()+'@gmail.com'
        # user.email = request.POST['email'].strip()
        user.username = request.POST['phone'].strip()
        user.phone = request.POST['phone'].strip()
        user.password = make_password(password1)
        user.save()
        my_group = Group.objects.get(name='customer') 
        my_group.user_set.add(user)
        customer = check_customer_existance(user)
        messages.success(request, _("registered successfully"))
        return redirect("login")
    else:
        return render(request, 'bookings/register/index.html')   

# BOOKING : select salon
@login_required(login_url='/members/login_user')
def select_salon(request):
    if request.method == "POST": 
        request.session['booking_salon'] = request.POST['salon']
        return redirect("select_branch")
    else: 
        context={
                'salons': Salon.objects.values_list('id', 'name','phone','logo')
            }
        return render(request, 'bookings/order/salon.html', context)

# BOOKING : select branch
@login_required(login_url='/members/login_user')
def select_branch(request):
    if request.method == "POST":       
        request.session['booking_branch'] = request.POST['branch']
        return redirect("select_service")        
    else:
        salon = Salon.objects.get(id=request.session.get('booking_salon'))
        context={
                'branches': Branch.objects.filter(salon=salon).filter(booking_status=True)
            }
        return render(request, 'bookings/order/branch.html', context)

# BOOKING : select services
def select_service(request):
    # branch id is set based on the custtent user loged in
    set_branch(request)
    if request.method == "POST":       
        if len(request.POST.getlist('services')) <1 :
            messages.error(request, _("select a service"))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))
        request.session['booking_services'] = request.POST.getlist('services')
        return redirect("select_employee")  
    else:
        branch = Branch.objects.get(id=request.session.get('booking_branch'))
        context={
                'services': Service.objects.filter(branch=branch),
            }
        return render(request, 'bookings/order/service.html', context)

# BOOKING : select employee
def select_employee(request):
    if request.method == "POST":  
        if not request.POST.get('employee') :
            messages.error(request, _("select a employee"))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))     
        request.session['booking_employee'] = request.POST.get('employee', False)        
        return redirect("select_date")  
    else:
        services = Service.objects.filter(branch_id=request.session.get('booking_branch')).filter(id__in=request.session.get('booking_services'))
        branch = Branch.objects.get(id=request.session.get('booking_branch'))  
        try:
            booking_emp = Employee.objects.get(id=request.session.get('booking_employee'))
        except ObjectDoesNotExist:
            booking_emp = None                          
        context={
                'employees': Employee.objects.values_list('id', 'name').filter(branch=branch).filter(status='active').filter(booking_enabled=True).exclude(position="branch manager"),
                'branch_data':branch,
                'booking_services':services,
                'total_service_price':sum(services.values_list('price', flat=True)),
                'booking_emp': booking_emp
            }
        return render(request, 'bookings/order/employee.html', context)

# BOOKING : select a date
def select_date(request):
    if request.method == "POST":       
        if (not request.POST.get('date')) or (request.POST.get('date')== '') :
            messages.error(request, _("select a date"))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/')) 
        # checking date selected is valid    
        booked_on = datetime.strptime(request.POST.get('date'), "%Y-%m-%d")
        if booked_on.date() < datetime.now().date():
            messages.error(request, _("select a valid date"))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/')) 
        request.session['booking_date'] = request.POST.get('date', False)
        return redirect("select_slot")  
    else:
        booking_services = Service.objects.filter(branch_id=request.session.get('booking_branch')).filter(id__in=request.session.get('booking_services'))
        branch = Branch.objects.get(id=request.session.get('booking_branch'))       
        context={
                'today':str(date.today()),
                'branch_data':branch,
                'booking_services':booking_services,
                'total_service_price':sum(booking_services.values_list('price', flat=True)),
                'booking_emp':Employee.objects.get(id=request.session.get('booking_employee'))
            }   
        return render(request, 'bookings/order/date.html', context)

# BOOKING : select time slots
def select_slot(request):
    if request.method == "POST":        
        if not request.user.is_authenticated:
            # setting selected time as session value for using after loged in or register
            request.session['booking_slot'] = request.POST.get('slot', False)
            return redirect("login")  
        else:
            request.session['booking_slot'] = request.POST.get('slot', False)        
        booking_slot = request.session.get('booking_slot')      
        booking_salon = request.session.get('booking_salon') 
        booking_branch = request.session.get('booking_branch') 
        booking_services = request.session.get('booking_services') 
        booking_employee = request.session.get('booking_employee') 
        booking_date = request.session.get('booking_date') 
        if EmployeeSchedules.objects.filter(schedule_start=booking_slot).filter(appointment_date=booking_date).filter(employee_id=request.session.get('booking_employee')).count() > 0 :
            messages.error(request,_('Ooooops ! the time is selected by another user. please choose another time hurry ....'))
            return redirect('select_slot')        
        shift_today = getShift(request.session.get('booking_date'),request.session.get('booking_branch'))
        # Blocking employee
        schedule = EmployeeSchedules()
        schedule.schedule_start = request.POST['slot'] 
        schedule.schedule_end = (datetime.strptime(request.POST['slot'], "%H:%M:%S") + timedelta(minutes=sumOfServiceDuration(request.session.get('booking_services')))).strftime("%H:%M:%S") 
        schedule.shift_start = shift_today[1] 
        schedule.shift_end = shift_today[2]
        schedule.appointment_date = booking_date
        schedule.branch_id = booking_branch
        schedule.employee_id = booking_employee
        # schedule.salon_id = booking_salon
        schedule.save()
        # Creating booking
        booking = Bookings()
        booking.appointment_date = booking_date
        booking.branch_id = booking_branch
        booking.customer = booking_customer(request)
        # booking.salon_id = booking_salon
        booking.duration = sumOfServiceDuration(request.session.get('booking_services'))
        booking.emp_block = schedule
        booking.employee_id = booking_employee
        booking.schedule_start = request.POST['slot'] 
        booking.schedule_end = (datetime.strptime(request.POST['slot'], "%H:%M:%S") + timedelta(minutes=sumOfServiceDuration(request.session.get('booking_services')))).strftime("%H:%M:%S") 
        booking.status = '0'
        # booking.custom_name = request.POST.get('custom_name')
        booking.save()           
        # saving booking services
        for service in booking_services:
            service = Service.objects.get(id=service)
            booking.service.add(service)
        connect_customer(request,booking.customer)
        removeSessions(request)  
        messages.success(request, _("You have been booked"))
        # Removing grbage collections
        gc.collect()
        return redirect(get_redirect_after_booked(request)) 
        # return redirect('customer_dashboard') 

    else:
        gc.collect()
        try:
            if "branch" in request.session.keys():
                booking_services = Service.objects.filter(branch_id=request.session.get('branch_id')).filter(id__in=request.session.get('booking_services'))
            else:
                booking_services = Service.objects.filter(branch_id=request.session.get('booking_branch')).filter(id__in=request.session.get('booking_services'))
            shift_today = getShift(request.session.get('booking_date'),request.session.get('booking_branch'))
            if not shift_today:
                messages.error(request, _("booking is off today"))
                return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/')) 
              
            service_duration = sumOfServiceDuration(request.session.get('booking_services'))

            customer_form = CustomerForm(user=request.user)
            context={
                'if_shift': True,
                'slots':create_slots(shift_today[1],shift_today[2],service_duration,request),
                'service_duration':service_duration,
                'shift_end_at':shift_today[2],
                'booking_services':booking_services,
                'total_service_price':sum(booking_services.values_list('price', flat=True)),
                'booking_emp':Employee.objects.get(id=request.session.get('booking_employee')),
                'branch_data':Branch.objects.get(id=request.session.get('booking_branch')),
                'current_slot': request.session.get('booking_slot').replace(':', '') if "booking_slot" in request.session.keys() else None ,
                'booking_date':request.session.get('booking_date').replace(':', '') if "booking_date" in request.session.keys() else None ,
                'customers':Customer.objects.filter(branch=request.session['branch'] if "branch" in request.session.keys() else request.session['booking_branch']),
                'customer_form':customer_form
            }    
        except ObjectDoesNotExist:
            context={
                'if_shift': False
            }  
        return render(request, 'bookings/order/slot.html', context)

# Delete booking
# parameter return_url is used to redirect after deleted
@login_required(login_url='/members/login_user')
def delete_booking(request, id,return_url):    
    booking = Bookings.objects.get(id=id)
    try:        
        booking.delete()
        if booking.emp_block_id is not None:
            try:        
                emp_booking = EmployeeSchedules.objects.get(id=booking.emp_block_id)
                emp_booking.delete()
            except ObjectDoesNotExist:
                pass 
        messages.success(request, _("Deleted"))
    except ObjectDoesNotExist:
        messages.success(request, _("Deleted"))
    gc.collect()
    return redirect(return_url)

# Method to clear all the bookings of a customer
@login_required(login_url='/members/login_user')
def clear_booking(request):
    try:        
        Bookings.objects.filter(customer=request.user).filter(status=1).delete()
    except ObjectDoesNotExist:
        pass
    messages.success(request, _("Deleted"))
    return redirect('customer_dashboard')

# Method to unblock a time slot,which is blocked by admin
@login_required(login_url='/members/login_user')
def unblock_slote(request,id):
    try:        
        emp_booking = EmployeeSchedules.objects.get(id=id)
        emp_booking.delete()
    except ObjectDoesNotExist:
        messages.error(request, _("Server error")) 
    messages.success(request, _("Deleted"))  
    return redirect('admin_block_slotes')    

# admin : create break times for salons
@login_required(login_url='/members/login_user')
def settings(request):
    if request.method == "POST":
        enable_salon = request.POST.get('booking_enabled', None) 
        branch = Branch.objects.get(id=request.session.get('branch_id'))
        if enable_salon :
            branch.booking_status = True
            branch.save()
        else:
            branch.booking_status = False
            branch.save()
        Employee.objects.filter(branch_id=request.session.get('branch_id')).update(booking_enabled=False)
        id_list = request.POST.getlist('booking_emps')
        Employee.objects.filter(id__in=id_list).update(booking_enabled=True)

        messages.success(request, _("Success"))  
        return redirect('booking_settings')
    else:
        from django.db.models import Count        
        context={
                'employees':Employee.objects.filter(branch_id=request.session.get('branch_id')).
                            # filter(salon_id=request.session.get('salon')).
                            annotate(schedules=Count('employeeschedules')).
                            values_list('id','name','booking_enabled','schedules'),                            
                'branch' : Branch.objects.get(id=request.session.get('branch_id'))
            }
        return render(request, 'bookings/settings/index.html', context)

# Method to update loged in user profile
def profile(request):    
    if request.method == "POST":
        user = CustomUser.objects.get(id=request.user.id)        
        first_name = request.POST.get('first_name', None).strip() 
        last_name = request.POST.get('last_name', None).strip()  
        email = request.POST.get('email', None).strip()  
        username = request.POST.get('username', None).strip()  
        password1 = request.POST.get('password1', None).strip()  
        password2 = request.POST.get('password2', None).strip() 
        if not first_name or not last_name or not email or not username :
            messages.error(request,_('Please fill all the data'))
            return redirect('booking_settings_profile') 
        else:
            user_existing = CustomUser.objects.filter(Q(email=email) | Q(username=username) ).filter(~Q(id=request.user.id)).count()
            if user_existing > 0:
                messages.error(request,_('either username or email is already existing'))
                return redirect('booking_settings_profile') 
            user.first_name = first_name    
            user.last_name = last_name    
            user.email = email    
            user.username = username    

        if (password1 and not password2) or (password2 and not password1) :
            messages.error(request,_('Please fill both passwords'))
            return redirect('booking_settings_profile')

        if (password1 and password2) and (password1 != password2):
            messages.error(request,_('Both passwords should be same'))
            return redirect('booking_settings_profile')

        if (password1 and password2) and (password1 == password2):
            if (len(password1) < 6) or  (len(password2) < 6):
                messages.error(request,_('password length be 6 or more than 6'))
                return redirect('booking_settings_profile')
            user.set_password(password1)
            user.save()
            messages.error(request,_('success'))
            return redirect('logout') 
        
        user.save()
        messages.error(request,_('success'))
        return redirect('customer_dashboard')        
    else:
        user = CustomUser.objects.get(id=request.user.id)
        form = CreateUserForm(instance=user)
        context = {
                'form':form,
            }
        return render(request, 'bookings/profile/index.html', context)

# booking from end users
def select_branch_services(request, slug):
    if request.method == "POST":       
        request.session['booking_services'] = request.POST.getlist('services')
        return redirect("select_employee")  
    else:     
        booking_services = Service.objects.filter(branch_id=request.session.get('booking_branch')).filter(id__in=request.session.get('booking_services')) if "booking_services" in request.session.keys() else None
        branch = Branch.objects.get(slug=slug)
        count = BookingShifts.objects.filter(branch=branch).count()
        if count < 1:
            messages.error(request, _("booking shifts still not added "))
        if not "booking_branch" in request.session.keys():
            request.session['booking_branch'] = branch.id 
        if not "booking_salon" in request.session.keys():
            request.session['booking_salon'] = branch.salon.id
        context={
                'services': Service.objects.filter(branch=branch),
                'slug':slug,
                'branch_data':branch,
                'booking_services':booking_services,
                'total_service_price':sum(booking_services.values_list('price', flat=True)) if "booking_services" in request.session.keys() else None ,
                'b_service_ids':request.session.get('booking_services'),
                'flag': True if count > 0 else False,
                'is_admin': True if 'branch' in request.session.keys() else False
            }
        return render(request, 'bookings/order/service.html', context)