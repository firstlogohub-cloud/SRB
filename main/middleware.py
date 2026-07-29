from django.contrib import messages
from django.shortcuts import render, redirect
from django.utils.translation import gettext as _
from .models import Shift, Branch
from subscriptions.features import (
    current_salon,
    feature_for_resolver_match,
    feature_locked_redirect_url,
    salon_has_feature,
)
class checkStartShiftMiddleware:
    
    def __init__(self, get_response):
        self.get_response = get_response


    def __call__(self, request):
        response = self.get_response(request)
        return response


    def process_view(self,request,view_func,view_args,view_kwargs):
        if request.user.is_authenticated and not request.user.is_superuser:
            if not request.user.groups.filter(name="support").exists():
                required_feature = feature_for_resolver_match(request.resolver_match)
                if required_feature:
                    salon = current_salon(request)
                    if salon and not salon_has_feature(salon, required_feature):
                        messages.error(request, _("This feature is available in the Professional package."))
                        return redirect(feature_locked_redirect_url())

        if 'create_order' in request.build_absolute_uri() or 'order' in request.build_absolute_uri() or 'commissions/' in request.build_absolute_uri() or 'create_purchase' in request.build_absolute_uri() and 'svg' not in request.build_absolute_uri() and 'report' not in request.build_absolute_uri() and 'svg' not in request.build_absolute_uri() and 'admin' not in request.build_absolute_uri() and 'total' not in request.build_absolute_uri():
            if request.user.is_authenticated:
                branch= Branch.objects.get(id=request.session['branch_id'])
                shift = Shift.objects.filter(branch=branch).last()
                if shift:
                    if shift.end_at:
                        return render(request,'start_shift.html',{})
                    else:
                        pass
                else:
                    print("noooooooooooooooooooooooooo shift")
                    return render(request,'start_shift.html',{})
            else:
                return redirect('login')
        else:
            pass
        if 'commissions' in request.build_absolute_uri():
                branch= Branch.objects.get(id=request.session['branch_id'])
                shift = Shift.objects.filter(branch=branch).last()
                if not shift:
                    return render(request,'start_shift.html',{})
                else:
                    pass


class checkBranchSession:
    
    def __init__(self, get_response):
        self.get_response = get_response


    def __call__(self, request):
        response = self.get_response(request)
        return response


    def process_view(self,request,view_func,view_args,view_kwargs):
            if request.user.is_authenticated:
                if request.user.is_superuser:
                    return None
                if not request.user.groups.exists():
                    return None
                group = request.user.groups.all()[0].name
                if group != 'customer' and group != "support":
                    if 'login' not in request.build_absolute_uri() and 'bookings/' not in request.build_absolute_uri() and 'logout' not in request.build_absolute_uri() and 'select' not in request.build_absolute_uri() and 'admin' not in request.build_absolute_uri() and 'register' not in request.build_absolute_uri() and 'save/register' not in request.build_absolute_uri() and 'salon' not in request.build_absolute_uri() and 'branch' not in request.build_absolute_uri() and 'service' not in request.build_absolute_uri() and 'employee' not in request.build_absolute_uri() and 'slot' not in request.build_absolute_uri() and 'date' not in request.build_absolute_uri() :
                        if 'branch_id' not in request.session:
                            return redirect('logout')
