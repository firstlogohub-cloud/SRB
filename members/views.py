from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login,logout
from django.contrib import messages
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.http import HttpResponseRedirect
from django.views.decorators.csrf import csrf_exempt
from tenants.models import Salon
from clients.models import Domain
from django_tenants.utils import schema_context
from django.db import transaction
from django_tenants.utils import schema_exists

@csrf_exempt
def login_user(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)
        if not user:
            messages.error(request, _("Invalid credentials."))
            return render(request, "authenticate/login.html")
        
        login(request, user)

        group = user.groups.first().name if user.groups.exists() else None

        # Public users → stay in public schema
        if group in ["customer", "support"]:
            return redirect(f"{group}_dashboard")

        # Staff/Admin → must belong to a salon
        tenant = user.user_salon
        if not tenant:
            messages.error(request, _("No salon assigned to this account."))
            return redirect("login")

        domain = tenant.domains.filter(is_primary=True).first()
        if not domain:
            messages.error(request, _("Salon domain not configured."))
            return redirect("login")

        # ✅ Redirect to TENANT DOMAIN
        return redirect(f"http://{domain.domain}/branches_list/")

    return render(request, "authenticate/login.html")


def home(request):
    # redirecting users to login page
    return redirect("login")


def logout_user(request):
    if request.user.is_authenticated:
        logout(request)
        request.session.flush()
    # return redirect("login")
    return HttpResponseRedirect("https://app.srbapp.com/login_user")
