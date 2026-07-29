from django.http import HttpResponse
from global_permissions.models import GlobalPermission
from django.shortcuts import redirect
from django.utils.translation import ugettext as _


def allowed_users(allowed_roles=[],allowed_perm=''):
    def decorator(view_func):
        def wrapper_func(request,*args, **kwargs):
            if request.user.is_superuser:
                return view_func(request,*args,**kwargs)
            group = None
            if request.user.groups.exists():
                group = request.user.groups.all()[0].name
                perm = GlobalPermission.objects.filter(user=request.user).filter(codename=allowed_perm)

                if group in allowed_roles:
                    return view_func(request,*args,**kwargs)
                elif perm:
                    return view_func(request,*args,**kwargs)
                else:
                    return redirect('page_not_found')
            else:
                return HttpResponse(_('no groups'))
        return wrapper_func
    return decorator
