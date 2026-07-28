from decimal import Decimal
import re
from django.db import connection
from django.utils.translation import ugettext as _
from main.models import Branch
from tenants.models import Salon
from members.models import CustomUser, Package
from subscriptions.models import Payments, Subscription
import datetime
from django.core.files.storage import FileSystemStorage
from django_tenants.utils import schema_context, get_tenant_model

def slugify(s):
    s = s.lower().strip()
    s = re.sub(r'[^\w\s-]', '', s)
    s = re.sub(r'[\s_-]+', '-', s)
    s = re.sub(r'^-+|-+$', '', s)
    return s

def validate_salon(request,self=False): 
    data_bag = dict()
    data_bag["flag"] = True
    data_bag["msg"] = ''
    if (request.POST['phone'].strip().isnumeric() == False) or (len(request.POST['phone'].strip()) < 10):
        data_bag["flag"] = False
        data_bag["msg"] = _('phone number is wrong')
    if self == False:
        user_existing = Salon.objects.filter(phone=request.POST['phone']).count()
    else:
        user_existing = Salon.objects.filter (phone=request.POST['phone']).exclude (phone=self.phone).count() # excluding the current user from queryset  
    if user_existing > 0:
        data_bag["flag"] = False
        data_bag["msg"] = _('phone is already existing')
    if not request.POST['phone'].strip().startswith('05'):
        data_bag["flag"] = False
        data_bag["msg"] = _('check the phone number format..!')   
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

def create_subscription(request,package,date_to):
    subscription = Subscription()
    subscription.date_from = request.POST.get('date_from', False)
    subscription.date_to = date_to
    subscription.branch_id = request.session.get('sub_branch')
    # subscription.salon_id = request.session.get('sub_salon')

    price = Decimal(str(package.price))
    tax = (price * Decimal("0.15")).quantize(Decimal("0.01"))
    total = price + tax

    subscription.price = price
    subscription.paid = request.POST.get('paid') or 0
    subscription.tax = tax
    subscription.total = total
    subscription.package = package

    if not request.user.is_anonymous:
        subscription.support_id = request.user.id
    subscription.save()
    return subscription.id 


def create_payment(request,branch_id,subscription_id):
    payment = Payments()
    payment.amount = request.POST.get('paid', False)
    payment.branch_id = branch_id
    payment.subscription_id = subscription_id
    if not request.user.is_anonymous:
        payment.support_id = request.user.id
    payment.save()

def renew_subscriber(request, branch_id, salon_id, package, date_to):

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
    price = Decimal(str(package.price))
    tax = (price * Decimal("0.15")).quantize(Decimal("0.01"))
    total = price + tax

    subscription.date_to = date_to
    subscription.price = price
    subscription.tax = tax
    subscription.paid = request.POST.get('paid') or 0
    subscription.total = total
    subscription.package = package

    if not request.user.is_anonymous:
        subscription.support_id = request.user.id

    subscription.save()

    # Payment in public schema
    with schema_context("public"):
        create_payment(request, branch_id, subscription.id)


      
def get_plan_date_until(request,package,branch):
    if request.POST.get('date_from'):
        sd = datetime.datetime.strptime(request.POST.get('date_from'), "%Y-%m-%d")
        date_to = sd + datetime.timedelta(days=package.days)
    else:
        sd = datetime.datetime.strptime(str(branch.date_to), "%Y-%m-%d")
        date_to = sd + datetime.timedelta(days=package.days)  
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
        
    # -------------------------------------------------------
    # نسخ صور الخدمات من الصالون المرجعي إلى صالون جديد
    # يُستدعى تلقائياً عند إنشاء صالون جديد
    # -------------------------------------------------------
    SOURCE_SCHEMA = "salon2"
    
    def seed_images_for_tenant(target_schema):
        from main.models import Image
        try:
            with schema_context(SOURCE_SCHEMA):
                source_images = list(Image.objects.all().values('id', 'image'))
        except Exception:
            return 0
        if not source_images:
            return 0
        inserted = 0
        try:
            with schema_context(target_schema):
                existing_ids = set(Image.objects.values_list('id', flat=True))
                to_create = [
                    Image(id=img['id'], image=img['image'])
                    for img in source_images
                    if img['id'] not in existing_ids
                ]
                if to_create:
                    Image.objects.bulk_create(to_create, ignore_conflicts=True)
                    inserted = len(to_create)
        except Exception:
            pass
        return inserted