"""mysalon URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf.urls import url
from django.conf import settings
from . import views
from django.conf.urls.static import static

urlpatterns = [
    # routes related with admin
    # path("branch/<slug:slug>", views.branch_details, name="branch_details"),
    path('', views.index, name="booking_index"),
    path('booking_list', views.booking_list, name="booking_list"),
    path('admin/slotes', views.admin_slotes, name="admin_booking_slotes"),
    path('admin/block_slotes', views.block_slotes, name="admin_block_slotes"),
    path('admin/unblock/<int:id>', views.unblock_slote, name="admin_unblock_slote"),
    path('admin/create', views.admin_bookings, name="admin_make_booking"),
    # routes related with customers
    path('register', views.register, name="register_for_booking"),
    path('customer/dashboard', views.customer_dashboard, name="customer_dashboard"),
    path('save/register', views.save_register, name="save_register"),
    path('salon', views.select_salon, name="select_salon"),
    path('branch', views.select_branch, name="select_branch"),
    
    # for end users
    path('service/<slug:slug>', views.select_branch_services, name="select_branch_services"),


    path('service', views.select_service, name="select_service"),
    path('employee', views.select_employee, name="select_employee"),
    path('date', views.select_date, name="select_date"),
    path('slot', views.select_slot, name="select_slot"),
    path('customer/lookup', views.booking_customer_lookup, name="booking_customer_lookup"),
    path('approval/<int:booking_id>/<str:action>', views.update_booking_approval, name="update_booking_approval"),
    # path('save/salon', views.save_salon, name="save_salon"),
    path('shifts', views.shifts, name="booking_shifts"),
    path('shifts/update', views.update, name="update_shift"),
    path('delete/<int:id>/<str:return_url>', views.delete_booking, name="delete_booking"),
    path('clear', views.clear_booking, name="clear_booking"),
    path('settings', views.settings, name="booking_settings"),
    path('user/profile', views.profile, name="booking_settings_profile"),

    # path(r'^i18n/', include('django.conf.urls.i18n')),
] 


admin.site.site_header = "Salon management"


