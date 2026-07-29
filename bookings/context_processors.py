from bookings.models import Bookings
from main.models import Branch
from datetime import datetime
from bookings.utils import build_branch_booking_path
from django_tenants.utils import tenant_context, get_tenant_model, get_public_schema_name

def booking_count(request):
    bookings = 0
    c_branch = None
    group = 'customer'
    public_booking_paths = (
        '/bookings/service',
        '/bookings/employee',
        '/bookings/date',
        '/bookings/slot',
        '/bookings/register',
        '/bookings/save/register',
        '/bookings/customer/dashboard',
    )
    is_public_booking_flow = request.path_info.startswith(public_booking_paths)

    # Determine user group safely
    if request.user and request.user.groups.exists():
        group = request.user.groups.first().name

    # Only query tenant tables if tenant is active
    tenant = getattr(request, 'tenant', None)
    if tenant and tenant.schema_name != get_public_schema_name():
        branch_id = request.session.get('branch') or request.session.get('branch_id')
        if branch_id:
            with tenant_context(tenant):
                try:
                    c_branch = Branch.objects.get(id=branch_id)
                    bookings = Bookings.objects.filter(
                        appointment_date=datetime.now().date(),
                        branch_id=branch_id,
                        status='0'
                    ).exclude(
                        approval_status=Bookings.APPROVAL_REJECTED
                    ).count()
                except Branch.DoesNotExist:
                    c_branch = None

    branch_link = None
    if c_branch:
        try:
            branch_link = build_branch_booking_path(c_branch)
        except Exception:
            branch_link = None

    return {
        'bookings_count': bookings,
        'booking_template': 'bookings/templates/main.html' if is_public_booking_flow or group == 'customer' else 'base.html',
        'branch_slug': c_branch.slug if c_branch else None,
        'branch_link': branch_link
    }



# from bookings.models import Bookings
# from datetime import datetime

# from main.models import Branch

# def booking_count(request):
#     group = 'customer' 
#     is_admin=True
#     c_branch = Branch.objects.get(id=request.session.get('branch')) if request.session.get('branch') else None
#     bookings = Bookings.objects.filter(appointment_date=datetime.now().date()).filter(branch_id=request.session.get('branch')).filter(status='0').count()  
#     if request.user:
#         if request.user.groups.exists():
#             group = request.user.groups.all()[0].name
#     else:
#         group = 'customer'                   
#     return {
#         'bookings_count': bookings,
#         'booking_template':'bookings/templates/main.html' if group == 'customer' else 'base.html',
#         'branch_slug':c_branch.slug if c_branch else None ,
#         'branch_link':c_branch.get_absolute_url if c_branch else None 
#         }
