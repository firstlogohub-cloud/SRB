from django.shortcuts import render, redirect
from .models import Shift, Branch
class checkStartShiftMiddleware:
    
    def __init__(self, get_response):
        self.get_response = get_response


    def __call__(self, request):
        response = self.get_response(request)
        return response


    def process_view(self,request,view_func,view_args,view_kwargs):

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
                group = request.user.groups.all()[0].name
                if group != 'customer' and group != "support":
                    if 'login' not in request.build_absolute_uri() and 'bookings/' not in request.build_absolute_uri() and 'logout' not in request.build_absolute_uri() and 'select' not in request.build_absolute_uri() and 'admin' not in request.build_absolute_uri() and 'register' not in request.build_absolute_uri() and 'save/register' not in request.build_absolute_uri() and 'salon' not in request.build_absolute_uri() and 'branch' not in request.build_absolute_uri() and 'service' not in request.build_absolute_uri() and 'employee' not in request.build_absolute_uri() and 'slot' not in request.build_absolute_uri() and 'date' not in request.build_absolute_uri() :
                        if 'branch_id' not in request.session:
                            return redirect('logout')
            

            
        
    