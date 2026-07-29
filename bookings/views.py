from multiprocessing import context
from re import L
from django.shortcuts import get_object_or_404, render
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from bookings.models import BookingShifts,EmployeeSchedules,Bookings
from django.contrib import messages
from django.shortcuts import render, redirect
from django.utils.translation import ugettext as _
from django.db import connection
from members.models import CustomUser
from subscriptions.notification_service import notify_new_booking
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from main.models import Branch,Service,Employee
import datetime
from bookings.utils import *
from tenants.models import Salon
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Sum,Aggregate
from django.db import transaction
from datetime import datetime,timedelta,time,date
from django.contrib.auth.decorators import login_required
import gc
from main.forms import CreateUserForm, CustomerForm
from django.db.models import Q
from django.views.decorators.http import require_POST
from main.decorators import allowed_users
# Create your views here.
def index(request):
    branch_id = request.session.get('branch_id') or request.session.get('branch')
    selected_date = date.today()
    requested_date = request.GET.get("date")
    if requested_date:
        try:
            selected_date = datetime.strptime(requested_date, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            messages.error(request, _("Invalid booking date."))

    selected_shift = getShift(str(selected_date), branch_id)
    if selected_shift:
        slots = list(admin_booking_view_time_slots(selected_shift[1], selected_shift[2]))
    else:
        slots = None
    schedules = {}
    if selected_shift:
        for i in range(len(slots)):
            schedules[i] = get_calendar_schedules(slots[i], request, selected_date)
    context = {
        'employees': Employee.objects.filter(branch=branch_id).values_list('id', 'name'),
        'slotes':slots,
        'schedules':schedules,
        'colours': ['#a7def7', '#ffbe69', '#ff9dbc','#6ed6ca','#a7def7','#f8d7da','#d4edda','#fff3cd','#cce5ff'],
        'selected_date': selected_date,
        'previous_date': selected_date - timedelta(days=1),
        'next_date': selected_date + timedelta(days=1),
        'is_today': selected_date == date.today(),
        'selected_bookings_count': Bookings.objects.filter(
            branch_id=branch_id,
            appointment_date=selected_date,
            status=False,
        ).exclude(approval_status=Bookings.APPROVAL_REJECTED).count(),
    }
    return render(request, 'bookings/admin/calendar_view.html', context)

# bookig list
def booking_list(request):
    if request.method == 'POST':
        if request.POST.get('range'):
            dates = request.POST.get('range', False).split("/")
            new_bookings = Bookings.objects.filter(branch_id=request.session.get('branch_id')).filter(appointment_date__range=(dates[0].strip(), dates[1].strip())).annotate(booking_total=Sum("service__price")).order_by('-id')
            context = {
                'bookings':new_bookings,
                'dates':  dates[0]+' / '+dates[1]
            }
        else:
            new_bookings = Bookings.objects.filter(branch_id=request.session.get('branch_id')).filter(appointment_date=date.today()).annotate(booking_total=Sum("service__price")).order_by('-id')
            context = {
                'bookings':new_bookings
            }
        return render(request, 'bookings/admin/index.html', context)
    else:
        new_bookings = Bookings.objects.filter(branch_id=request.session.get('branch_id')).filter(appointment_date=date.today()).annotate(booking_total=Sum("service__price")).order_by('-id')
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
            'services': Service.objects.filter(branch=branch),
            'branch_data': branch,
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
    customer = check_customer_existance(request.user)
    branch_id = request.session.get('booking_branch') or request.session.get('branch_id') or request.session.get('branch')
    if branch_id and not customer.branch.filter(id=branch_id).exists():
        branch = Branch.objects.filter(id=branch_id).first()
        if branch:
            customer.branch.add(branch)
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
    branch, response = _booking_branch_or_redirect(request)
    if response:
        return response
    if request.method == "POST":
        if len(request.POST.getlist('services')) <1 :
            messages.error(request, _("select a service"))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))
        request.session['booking_services'] = request.POST.getlist('services')
        return redirect("select_employee")
    else:
        context={
                'services': Service.objects.filter(branch=branch),
                'branch_data': branch,
                'booking_services': Service.objects.filter(branch=branch).filter(id__in=request.session.get('booking_services')) if "booking_services" in request.session.keys() else None,
                'total_service_price': sum(Service.objects.filter(branch=branch).filter(id__in=request.session.get('booking_services')).values_list('price', flat=True)) if "booking_services" in request.session.keys() else None,
                'b_service_ids': request.session.get('booking_services'),
            }
        return render(request, 'bookings/order/service.html', context)


def _selected_service_ids(request):
    return request.session.get('booking_services') or []


def _booking_branch_or_redirect(request):
    branch_id = request.session.get('booking_branch') or request.session.get('branch_id') or request.session.get('branch')
    if not branch_id:
        messages.error(request, _("select a branch"))
        return None, redirect("booking_index")
    try:
        branch = Branch.objects.get(id=branch_id)
        request.session['booking_branch'] = branch.id
        if branch.salon_id:
            request.session['booking_salon'] = branch.salon_id
        return branch, None
    except (Branch.DoesNotExist, ValueError, TypeError):
        messages.error(request, _("booking link is invalid"))
        return None, redirect("booking_index")


def _redirect_to_service_step(request, branch):
    messages.error(request, _("select a service"))
    if branch and branch.slug:
        return redirect("select_branch_services", slug=branch.slug)
    return redirect("select_service")


def _next_available_booking_date(request, branch, start_date, days=30):
    original_date = request.session.get('booking_date')
    service_duration = sumOfServiceDuration(_selected_service_ids(request)) or 0
    try:
        for offset in range(1, days + 1):
            candidate = start_date + timedelta(days=offset)
            candidate_value = candidate.strftime("%Y-%m-%d")
            shift = getShift(candidate_value, branch.id)
            if not shift:
                continue
            request.session['booking_date'] = candidate_value
            if create_slots(shift[1], shift[2], service_duration, request):
                return candidate_value
    finally:
        if original_date:
            request.session['booking_date'] = original_date
        elif 'booking_date' in request.session:
            del request.session['booking_date']
    return None


# BOOKING : select employee
def select_employee(request):
    if request.method == "POST":
        branch, response = _booking_branch_or_redirect(request)
        if response:
            return response
        if not _selected_service_ids(request):
            return _redirect_to_service_step(request, branch)
        if not request.POST.get('employee') :
            messages.error(request, _("select a employee"))
            return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))
        request.session['booking_employee'] = request.POST.get('employee', False)
        return redirect("select_date")
    else:
        branch, response = _booking_branch_or_redirect(request)
        if response:
            return response
        service_ids = _selected_service_ids(request)
        if not service_ids:
            return _redirect_to_service_step(request, branch)
        services = Service.objects.filter(branch=branch).filter(id__in=service_ids)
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
        branch, response = _booking_branch_or_redirect(request)
        if response:
            return response
        if not _selected_service_ids(request):
            return _redirect_to_service_step(request, branch)
        if not request.session.get('booking_employee'):
            messages.error(request, _("select a employee"))
            return redirect("select_employee")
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
        branch, response = _booking_branch_or_redirect(request)
        if response:
            return response
        service_ids = _selected_service_ids(request)
        if not service_ids:
            return _redirect_to_service_step(request, branch)
        if not request.session.get('booking_employee'):
            messages.error(request, _("select a employee"))
            return redirect("select_employee")
        booking_services = Service.objects.filter(branch=branch).filter(id__in=service_ids)
        context={
                'today':str(date.today()),
                'branch_data':branch,
                'booking_services':booking_services,
                'total_service_price':sum(booking_services.values_list('price', flat=True)),
                'booking_emp':Employee.objects.get(id=request.session.get('booking_employee'))
            }
        return render(request, 'bookings/order/date.html', context)

# BOOKING : select time slots
def _booking_phone_variants(value):
    digits = "".join(character for character in str(value or "") if character.isdigit())
    if digits.startswith("00966"):
        digits = digits[2:]
    variants = {digits}
    if digits.startswith("9665") and len(digits) == 12:
        variants.update({"0" + digits[3:], digits[3:]})
    elif digits.startswith("05") and len(digits) == 10:
        variants.update({digits[1:], "966" + digits[1:]})
    elif digits.startswith("5") and len(digits) == 9:
        variants.update({"0" + digits, "966" + digits})
    return {item for item in variants if item}


def _registered_booking_customer(branch_id, phone):
    variants = _booking_phone_variants(phone)
    if not variants:
        return None
    return (
        Customer.objects.filter(branch__id=branch_id, phone__in=variants)
        .order_by("id")
        .first()
    )


@require_POST
def booking_customer_lookup(request):
    branch, response = _booking_branch_or_redirect(request)
    if response:
        return JsonResponse({"ok": False, "message": _("The booking link is no longer available.")}, status=400)
    customer = _registered_booking_customer(branch.id, request.POST.get("phone"))
    if not customer:
        return JsonResponse(
            {
                "ok": False,
                "message": _(
                    "This phone number is not registered with the branch. Please contact the branch to register before booking."
                ),
            },
            status=404,
        )
    return JsonResponse(
        {
            "ok": True,
            "customer": {
                "name": customer.name,
                "phone": customer.phone,
            },
        }
    )


def select_slot(request):
    if request.method == "POST":
        branch, response = _booking_branch_or_redirect(request)
        if response:
            return response
        if not _selected_service_ids(request):
            return _redirect_to_service_step(request, branch)
        if not request.session.get('booking_employee'):
            messages.error(request, _("select a employee"))
            return redirect("select_employee")
        if not request.session.get('booking_date'):
            messages.error(request, _("select a date"))
            return redirect("select_date")
        if not request.POST.get('slot'):
            messages.error(request, _("select a time"))
            return redirect("select_slot")
        request.session['booking_slot'] = request.POST.get('slot', False)
        is_admin_booking = "branch" in request.session.keys()
        if is_admin_booking:
            try:
                selected_customer = Customer.objects.get(
                    id=request.POST.get("customer"),
                    branch=branch,
                )
            except (Customer.DoesNotExist, TypeError, ValueError):
                messages.error(request, _("Please choose a registered customer."))
                return redirect("select_slot")
        else:
            selected_customer = _registered_booking_customer(
                branch.id,
                request.POST.get("customer_phone"),
            )
            if not selected_customer:
                return JsonResponse(
                    {
                        "ok": False,
                        "message": _(
                            "This phone number is not registered with the branch. Please contact the branch to register before booking."
                        ),
                    },
                    status=400,
                )
        booking_slot = request.session.get('booking_slot')
        booking_salon = request.session.get('booking_salon')
        booking_branch = request.session.get('booking_branch')
        booking_services = request.session.get('booking_services')
        booking_employee = request.session.get('booking_employee')
        booking_date = request.session.get('booking_date')
        shift_today = getShift(request.session.get('booking_date'),request.session.get('booking_branch'))
        if not shift_today:
            messages.error(request, _("booking is off today"))
            return redirect('select_date')

        service_duration = sumOfServiceDuration(request.session.get('booking_services')) or 0
        if not is_slot_available_for_request(request, booking_slot, service_duration, shift_today[1], shift_today[2]):
            messages.error(request,_('Ooooops ! the time is selected by another user. please choose another time hurry ....'))
            return redirect('select_slot')
        # Blocking employee
        slot_start_dt, slot_end_dt = booking_slot_interval(booking_date, request.POST['slot'], service_duration, shift_today[1], shift_today[2])
        with transaction.atomic():
            # Serialize booking attempts for the same employee so two customers
            # cannot reserve the same interval at the same moment.
            Employee.objects.select_for_update().get(id=booking_employee, branch_id=booking_branch)
            if not is_slot_available_for_request(request, booking_slot, service_duration, shift_today[1], shift_today[2]):
                messages.error(request,_('Ooooops ! the time is selected by another user. please choose another time hurry ....'))
                return redirect('select_slot')

            schedule = EmployeeSchedules()
            schedule.schedule_start = slot_start_dt.time()
            schedule.schedule_end = slot_end_dt.time()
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
            booking.customer = selected_customer
            # booking.salon_id = booking_salon
            booking.duration = service_duration
            booking.emp_block = schedule
            booking.employee_id = booking_employee
            booking.schedule_start = slot_start_dt.time()
            booking.schedule_end = slot_end_dt.time()
            booking.status = '0'
            booking.approval_status = Bookings.APPROVAL_PENDING
            # booking.custom_name = request.POST.get('custom_name')
            booking.save()
            # saving booking services
            for service in booking_services:
                service = Service.objects.get(id=service)
                booking.service.add(service)
        try:
            notify_new_booking(booking, actor=request.user if request.user.is_authenticated else None)
        except Exception:
            pass
        removeSessions(request)
        messages.success(request, _("You have been booked"))
        # Removing grbage collections
        gc.collect()
        if not is_admin_booking:
            return JsonResponse(
                {
                    "ok": True,
                    "message": _("Your booking request has been submitted successfully and is awaiting branch confirmation."),
                    "booking": {
                        "id": booking.id,
                        "customer_name": booking.customer.name,
                        "customer_phone": booking.customer.phone,
                        "employee": booking.employee.name,
                        "date": str(booking.appointment_date),
                        "start": booking.schedule_start.strftime("%H:%M"),
                        "end": booking.schedule_end.strftime("%H:%M"),
                    },
                }
            )
        return redirect(get_redirect_after_booked(request))
        # return redirect('customer_dashboard')

    else:
        gc.collect()
        branch, response = _booking_branch_or_redirect(request)
        if response:
            return response
        if not _selected_service_ids(request):
            return _redirect_to_service_step(request, branch)
        if not request.session.get('booking_employee'):
            messages.error(request, _("select a employee"))
            return redirect("select_employee")
        if not request.session.get('booking_date'):
            messages.error(request, _("select a date"))
            return redirect("select_date")
        try:
            if "branch" in request.session.keys():
                booking_services = Service.objects.filter(branch_id=request.session.get('branch_id')).filter(id__in=request.session.get('booking_services'))
            else:
                booking_services = Service.objects.filter(branch_id=request.session.get('booking_branch')).filter(id__in=request.session.get('booking_services'))
            shift_today = getShift(request.session.get('booking_date'),request.session.get('booking_branch'))
            if not shift_today:
                selected_date = datetime.strptime(request.session.get('booking_date'), "%Y-%m-%d").date()
                next_available_date = _next_available_booking_date(request, branch, selected_date)
                customer_form = CustomerForm(user=request.user)
                context={
                    'if_shift': False,
                    'next_available_date': next_available_date,
                    'booking_services':booking_services,
                    'total_service_price':sum(booking_services.values_list('price', flat=True)),
                    'booking_emp':Employee.objects.get(id=request.session.get('booking_employee')),
                    'branch_data':branch,
                    'booking_date':request.session.get('booking_date'),
                    'customers':Customer.objects.filter(branch=request.session['branch'] if "branch" in request.session.keys() else request.session['booking_branch']),
                    'customer_form':customer_form
                }
                return render(request, 'bookings/order/slot.html', context)

            service_duration = sumOfServiceDuration(request.session.get('booking_services'))
            slots = create_slots(shift_today[1],shift_today[2],service_duration,request)
            selected_date = datetime.strptime(request.session.get('booking_date'), "%Y-%m-%d").date()

            customer_form = CustomerForm(user=request.user)
            context={
                'if_shift': True,
                'slots':slots,
                'next_available_date': _next_available_booking_date(request, branch, selected_date) if not slots else None,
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


@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['salon manager'], allowed_perm='bookings')
@require_POST
def update_booking_approval(request, booking_id, action):
    branch_id = request.session.get("branch_id") or request.session.get("branch")
    booking = get_object_or_404(Bookings, id=booking_id, branch_id=branch_id)
    if action == "confirm":
        if booking.approval_status == Bookings.APPROVAL_REJECTED:
            messages.error(request, _("A rejected booking cannot be confirmed because its time was released."))
        else:
            booking.approval_status = Bookings.APPROVAL_CONFIRMED
            booking.save(update_fields=["approval_status", "updated_at"])
            messages.success(request, _("Booking confirmed successfully."))
    elif action == "reject":
        booking.approval_status = Bookings.APPROVAL_REJECTED
        schedule = booking.emp_block
        booking.emp_block = None
        booking.save(update_fields=["approval_status", "emp_block", "updated_at"])
        if schedule:
            schedule.delete()
        messages.success(request, _("Booking rejected and the appointment time is available again."))
    else:
        return JsonResponse({"ok": False, "message": _("Invalid action.")}, status=400)
    return redirect(request.POST.get("next") or "booking_list")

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
        context['branch_link'] = build_branch_booking_url(request, context['branch'])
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
    if not slug or slug == "None":
        messages.error(request, _("booking link is invalid"))
        return redirect("booking_index")

    branch = Branch.objects.filter(slug=slug, booking_status=True).first()
    if not branch:
        messages.error(request, _("booking link is invalid"))
        return redirect("booking_index")

    if not getattr(getattr(branch, "salon", None), "has_booking_access", False):
        messages.error(request, _("booking link is invalid"))
        return redirect("booking_index")

    previous_branch = request.session.get('booking_branch')
    if previous_branch and str(previous_branch) != str(branch.id):
        for key in ("booking_services", "booking_employee", "booking_date", "booking_slot"):
            if key in request.session:
                del request.session[key]

    request.session['booking_branch'] = branch.id
    if branch.salon_id:
        request.session['booking_salon'] = branch.salon_id

    if request.method == "POST":
        if len(request.POST.getlist('services')) < 1:
            messages.error(request, _("select a service"))
            return redirect("select_branch_services", slug=slug)
        request.session['booking_services'] = request.POST.getlist('services')
        for key in ("booking_employee", "booking_date", "booking_slot"):
            if key in request.session:
                del request.session[key]
        return redirect("select_employee")
    else:
        booking_services = Service.objects.filter(branch=branch).filter(id__in=_selected_service_ids(request)) if _selected_service_ids(request) else None
        count = BookingShifts.objects.filter(branch=branch).count()
        if count < 1:
            messages.error(request, _("booking shifts still not added "))
        context={
                'services': Service.objects.filter(branch=branch),
                'slug':slug,
                'branch_data':branch,
                'booking_services':booking_services,
                'total_service_price':sum(booking_services.values_list('price', flat=True)) if booking_services else None ,
                'b_service_ids':request.session.get('booking_services'),
                'flag': True if count > 0 else False,
                'is_admin': True if 'branch' in request.session.keys() else False
            }
        return render(request, 'bookings/order/service.html', context)
