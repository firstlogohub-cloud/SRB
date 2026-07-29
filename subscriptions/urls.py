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
from . import srb_whatsapp_views
from django.conf.urls.static import static

urlpatterns = [
    # routes related with admin
    # path("branch/<slug:slug>", views.branch_details, name="branch_details"),
    path('support_dashboard', views.dashboard, name="support_dashboard"),
    path('choose-subscription-plan', views.choose_subscription_plan, name="choose_subscription_plan"),
    path('add_subscription', views.add_subscription, name="add_subscription"),
    path('new-salon/send-phone-otp', views.send_new_salon_phone_otp, name="send_new_salon_phone_otp"),
    path('new-salon/verify-phone-otp', views.verify_new_salon_phone_otp, name="verify_new_salon_phone_otp"),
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
    path('salon/delete/<int:id>', views.delete_salon, name="delete_salon"),

    path('subscription_payment', views.subscription_payment, name="subscription_payment"),
    path('subscription_invoice/<int:id>', views.subscription_invoice, name="subscription_invoice"),

    path('branch/update/<slug:slug>', views.update_branch, name="update_branch"),
    # path('branch/update/<slug:slug>', views.update_branch, name="update_branch"),
    path('salon/update/<int:id>', views.support_update_salon, name="update_salon"),
    path('srb-whatsapp/', srb_whatsapp_views.dashboard, name="srb_whatsapp_dashboard"),
    path('srb-whatsapp/config', srb_whatsapp_views.config, name="srb_whatsapp_config"),
    path('srb-whatsapp/templates', srb_whatsapp_views.templates_list, name="srb_whatsapp_templates"),
    path('srb-whatsapp/templates/create', srb_whatsapp_views.template_create, name="srb_whatsapp_template_create"),
    path('srb-whatsapp/templates/<int:pk>/edit', srb_whatsapp_views.template_edit, name="srb_whatsapp_template_edit"),
    path('srb-whatsapp/templates/<int:pk>/archive', srb_whatsapp_views.template_archive, name="srb_whatsapp_template_archive"),
    path('srb-whatsapp/template-categories', srb_whatsapp_views.template_categories, name="srb_whatsapp_template_categories"),
    path('srb-whatsapp/template-categories/<int:pk>/toggle', srb_whatsapp_views.template_category_toggle, name="srb_whatsapp_template_category_toggle"),
    path('srb-whatsapp/automations', srb_whatsapp_views.automations_list, name="srb_whatsapp_automations"),
    path('srb-whatsapp/automations/create', srb_whatsapp_views.automation_create, name="srb_whatsapp_automation_create"),
    path('srb-whatsapp/automations/<int:pk>/edit', srb_whatsapp_views.automation_edit, name="srb_whatsapp_automation_edit"),
    path('srb-whatsapp/automations/<int:pk>/toggle', srb_whatsapp_views.automation_toggle, name="srb_whatsapp_automation_toggle"),
    path('srb-whatsapp/automations/<int:pk>/test', srb_whatsapp_views.automation_test, name="srb_whatsapp_automation_test"),
    path('srb-whatsapp/send', srb_whatsapp_views.manual_send, name="srb_whatsapp_send"),
    path('srb-whatsapp/salons/search', srb_whatsapp_views.salon_search, name="srb_whatsapp_salon_search"),
    path('srb-whatsapp/notification-logs', srb_whatsapp_views.notification_logs, name="srb_whatsapp_notification_logs"),
    path('srb-whatsapp/logs', srb_whatsapp_views.notification_logs, name="srb_whatsapp_logs"),
    path('srb-whatsapp/campaigns', srb_whatsapp_views.campaigns_list, name="srb_whatsapp_campaigns"),
    path('srb-whatsapp/campaigns/<int:pk>', srb_whatsapp_views.campaign_detail, name="srb_whatsapp_campaign_detail"),

    path('update_user/<str:pk>', views.update_user, name="update_subscription_user"),
    path('login_as/<str:pk>', views.login_as, name="login_as"),

] 


admin.site.site_header = "Salon management"


