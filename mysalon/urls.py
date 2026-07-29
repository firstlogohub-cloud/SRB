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
from django.conf.urls.static import static
from subscriptions import notification_views, views as subscription_views

urlpatterns = [
    path('admin/clearcache/', include('clearcache.urls')),
    path('khalifa_admin/', admin.site.urls),
    path('', include('main.urls')),
    url('', include('pwa.urls')),
    path("subscribe/plans", subscription_views.public_subscription_plans, name="public_subscription_plans"),
    path("subscribe/start", subscription_views.public_subscription_start, name="public_subscription_start"),
    path("subscribe/new-salon", subscription_views.public_new_salon, name="public_new_salon"),
    path("subscribe/existing-salon", subscription_views.public_existing_salon_select, name="public_existing_salon_select"),
    path("subscribe/branch", subscription_views.public_subscription_branch, name="public_subscription_branch"),
    path("subscribe/manager", subscription_views.public_add_manager, name="public_add_manager"),
    path("subscribe/cashier", subscription_views.public_add_cashier, name="public_add_cashier"),
    path("subscribe/dates", subscription_views.public_subscription_dates, name="public_subscription_dates"),
    path("subscribe/existing-branch", subscription_views.public_existing_branch_request, name="public_existing_branch_request"),
    path("subscribe/new-salon/send-phone-otp", subscription_views.public_send_new_salon_phone_otp, name="public_send_new_salon_phone_otp"),
    path("subscribe/new-salon/verify-phone-otp", subscription_views.public_verify_new_salon_phone_otp, name="public_verify_new_salon_phone_otp"),
    path("subscribe/payment", subscription_views.public_subscription_payment, name="public_subscription_payment"),
    path("subscribe/received", subscription_views.public_subscription_received, name="public_subscription_received"),
    path('members/', include('django.contrib.auth.urls')),
    path('members/', include('members.urls')),
    path("subscribe/", subscription_views.public_subscription_plans, name="public_subscription_home"),
    path('i18n/', include('django.conf.urls.i18n')),
    path('bookings/', include('bookings.urls')),
    path("invoicing/", include("invoicing.urls")),
    path("ai/", include("tenant_ai.urls", namespace="tenant_ai")),
    path("twilio/", include("salon_twilio.urls", namespace="salon_twilio")),
    path("whatsapp/", include("whatsapp_app.urls", namespace="whatsapp_app")),
    path("notifications/", notification_views.notifications_page, name="notifications_page"),
    path("notifications/feed/", notification_views.notifications_feed, name="notifications_feed"),
    path("notifications/mark-read/", notification_views.notifications_mark_read, name="notifications_mark_read"),
    path("notifications/open/<int:pk>/", notification_views.notifications_open, name="notifications_open"),
    # path(r'^i18n/', include('django.conf.urls.i18n')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


admin.site.site_header = "Salon management"


