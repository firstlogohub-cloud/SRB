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
    path('support_dashboard', views.dashboard, name="support_dashboard"),
    path('add_subscription', views.add_subscription, name="add_subscription"),
    path('existing_salon/<int:id>', views.existing_salon, name="existing_salon"),
    path('subscription/<slug:slug>', views.subscription_view, name="subscription_view"),
    path('new_salon', views.new_salon, name="new_salon"),
    path('branch', views.branch, name="subscription_branch"),
    path('add_manager', views.add_manager, name="add_manager"),
    path('add_cachier', views.add_cachier, name="add_cachier"),
    path('add_new_cashier/<int:pk>', views.add_cashier_if_not_exist, name="add_cashier_if_not_exist"),
    path('add_new_manager/<int:pk>', views.add_manager_if_not_exist, name="add_manager_if_not_exist"),
    path('sub_dates', views.sub_dates, name="sub_dates"),
    path('renew_subscription', views.renew_subscription, name="renew_subscription"),
    
    path('packages', views.subscription_packages, name="subscription_packages"),
    path('packages/<int:id>', views.packages_edit, name="packages_edit"),
    path('packages/delete/<int:id>', views.packages_delete, name="packages_delete"),

    path('subscription_payment', views.subscription_payment, name="subscription_payment"),
    path('subscription_invoice/<int:id>', views.subscription_invoice, name="subscription_invoice"),

    path('branch/update/<slug:slug>', views.update_branch, name="update_branch"),
    # path('branch/update/<slug:slug>', views.update_branch, name="update_branch"),
    path('salon/update/<int:id>', views.support_update_salon, name="update_salon"),
    
    path('update_user/<str:pk>', views.update_user, name="update_subscription_user"),
    path('login_as/<str:pk>', views.login_as, name="login_as"),

] 


admin.site.site_header = "Salon management"


