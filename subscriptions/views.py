from decimal import Decimal
from django.shortcuts import render
from django.shortcuts import render, redirect
from main.fatoora import Fatoora
from main.models import Branch
from django.core.files.storage import FileSystemStorage
from members.models import CustomUser
from mysalon.settings import KSA_VAT
from subscriptions.forms import PackageForm
from members.models import Package
# from subscriptions.models import subscriptionPackage
from subscriptions.utils import *
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.contrib import messages
from django.utils.translation import ugettext as _
from django.db.models import F,Q
from main.forms import CreateUserForm
from main.decorators import allowed_users
from django.contrib.auth.decorators import login_required
import datetime
from django.http import HttpResponseRedirect
from django.core.exceptions import ObjectDoesNotExist
from django.conf import settings
from django.http import HttpResponseRedirect
from django.views.decorators.clickjacking import xframe_options_exempt
from django.contrib.auth import login
from tenants.models import Salon
from django.utils.text import slugify
from django_tenants.utils import schema_context
from clients.models import Domain
from django.db import transaction
from unidecode import unidecode
from django_tenants.utils import schema_context, get_tenant_model
from subscriptions.models import Subscription
# Create your views here.
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])


def dashboard(request):
    TenantModel = get_tenant_model()

    all_branches = []

    # Loop through all tenants
    for tenant in TenantModel.objects.exclude(schema_name="public"):
        with schema_context(tenant.schema_name):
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

    context = {
        'branches': all_branches,
        'subscriptions': Subscription.objects.order_by('-created_at'),  # public schema
    }

    return render(request, 'subscriptions/view/index.html', context)


# Method to add subscription
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def add_subscription(request):
    context = {
        'salons' : Salon.objects.values_list('id', 'name')
    }
    return render(request, 'subscriptions/add/index.html',context)

# setting selected salon as current salon
@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def existing_salon(request,id):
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
                return render(request, 'subscriptions/add/manager.html')

            return redirect("add_cachier")

        return render(request, 'subscriptions/add/manager.html')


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

    return render(request, 'subscriptions/add/cachier.html')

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

    context = {'branch': branch}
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

    context = {'branch': branch}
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

        removeSessions(request)
        messages.success(request, _("subscription created..!"))
        return redirect("add_subscription")




    return render(request, 'subscriptions/add/dates.html',{'plans':Package.objects.all(),'tax_percent':KSA_VAT})
# creating new salon for subscrition

def generate_slug_from_arabic(name):
    # Convert Arabic text to Latin phonetic
    latin_text = unidecode(name)
    # Slugify normally
    return slugify(latin_text)

@login_required(login_url='/members/login_user')
@allowed_users(allowed_roles=['support'])
def new_salon(request):
    if request.method == 'POST':
        response = validate_salon(request)
        if not response['flag']:
            messages.error(request, response['msg'])
            return redirect('add_subscription')

        with transaction.atomic():

            salon = Salon()
            salon.name = request.POST.get('name')
            salon.tax_status = True if request.POST.get('tax_status') else False
            salon.demo = True if request.POST.get('demo') else False
            salon.tax_number = request.POST.get('tax_number')
            salon.phone = request.POST.get('phone')

            # Save logo
            if request.FILES.get('logo'):
                logo = request.FILES['logo']
                fss = FileSystemStorage(
                    location='/home/srbappcom/public_html/app.srbapp.com/media/logos'
                )
                filename = fss.save(logo.name, logo)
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

        request.session['sub_salon'] = salon.id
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
        with schema_context(salon.schema_name):
            branch = Branch()
            branch.name = request.POST.get('name')
            branch.salon = salon
            branch.location = request.POST.get('location')
            branch.booking_status = 1 if request.POST.get('booking_enabled') else 0
            branch.description = request.POST.get('description')
            branch.gender_type = request.POST.get('gender')
            branch.lat = request.POST.get('latitude')
            branch.longt = request.POST.get('longitude')

            # -------------------------------
            # SCHEMA‑PREFIXED, DASH‑SAFE SLUG
            # -------------------------------
            raw_slug = request.POST.get('slug') or ""
            schema = salon.schema_name.lower()
            full_slug = f"{schema}-{raw_slug}".lower()
            branch.slug = full_slug
            # -------------------------------

            if request.FILES.get('banner'):
                banner = request.FILES['banner']
                fss = FileSystemStorage(location='media/banners')
                file = fss.save(banner.name, banner)
                branch.banner = 'banners/' + file

            branch.save()

            request.session['sub_branch'] = branch.id
            request.session['sub_branch_slug'] = branch.slug

        return redirect("add_manager")

    return render(
        request,
        'subscriptions/add/branch.html',
        {'map_key': settings.GOOGLE_MAP_KEY}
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
    # subs = Subscription.objects.filter(branch_id=branch.id)
    subs = Subscription.objects.filter(branch_id=branch.id,salon=branch.salon)

    sub_total_due = sum(i.total for i in subs)
    sub_total_paid = sum(i.paid for i in subs)

    context = {
        'branch': branch,
        'flag': flag,
        'plans': Package.objects.all(),  # public schema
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

    package = Package.objects.get(id=package_id)

    # 1. Find tenant schema
    tenant_schema = None
    tenant_branch = None

    for tenant in TenantModel.objects.exclude(schema_name="public"):
        with schema_context(tenant.schema_name):
            b = Branch.objects.filter(id=branch_id).first()
            if b:
                tenant_schema = tenant.schema_name
                tenant_branch = b
                break

    if not tenant_branch:
        messages.error(request, _("Branch not found in any tenant."))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    # 2. Validate payment
    paid_amount = Decimal(request.POST.get('paid') or 0)
    tax_amount = Decimal(request.POST.get('tax_amount') or 0)
    total = Decimal(package.price) + tax_amount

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
        renew_subscriber( request, branch_id=tenant_branch.id, salon_id=tenant_branch.salon_id, package=package, date_to=date_to )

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

        # Step 2: now switch to tenant schema
        with schema_context(tenant_schema):

            # Create payment inside tenant schema
            create_payment(request, branch_id, sub_id)

            # Update subscription inside tenant schema
            Subscription.objects.filter(id=sub_id).update(paid=F('paid') + paid)

        messages.success(request, _('successful..!'))
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))


@xframe_options_exempt
def subscription_invoice(request,id):
    subscription = Subscription.objects.get(id=id)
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
            logo = request.FILES['logo']
            fss = FileSystemStorage(location='/home/srbappcom/public_html/app.srbapp.com/media/logos')
            file = fss.save(logo.name, logo)
            salon.logo = 'logos/' + file

        salon.save()
        messages.success(request, _('successfull..!'))
        return redirect("support_dashboard")

    return render(request, 'subscriptions/update/salon.html', {'salon': salon})
 
        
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

    # Get primary domain for this tenant
    domain = tenant.domains.filter(is_primary=True).first()
    if not domain:
        messages.error(request, _("Salon domain not configured."))
        return redirect("login")

    # Redirect to tenant domain (same as normal tenant login)
    return redirect(f"http://{domain.domain}/branches_list/")
