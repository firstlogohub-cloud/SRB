from django.urls import path, include
from django.conf.urls.i18n import set_language
from . import views
from subscriptions import notification_views
from subscriptions import views as subscription_views
from django.conf import settings
from django.conf.urls.static import static
urlpatterns = [
    path('subscribe/', subscription_views.public_subscription_plans, name="public_subscription_home"),
    path('subscribe/plans', subscription_views.public_subscription_plans, name="public_subscription_plans"),
    path('subscribe/start', subscription_views.public_subscription_start, name="public_subscription_start"),
    path('subscribe/new-salon', subscription_views.public_new_salon, name="public_new_salon"),
    path('subscribe/existing-salon', subscription_views.public_existing_salon_select, name="public_existing_salon_select"),
    path('subscribe/branch', subscription_views.public_subscription_branch, name="public_subscription_branch"),
    path('subscribe/manager', subscription_views.public_add_manager, name="public_add_manager"),
    path('subscribe/cashier', subscription_views.public_add_cashier, name="public_add_cashier"),
    path('subscribe/dates', subscription_views.public_subscription_dates, name="public_subscription_dates"),
    path('subscribe/existing-branch', subscription_views.public_existing_branch_request, name="public_existing_branch_request"),
    path('subscribe/new-salon/send-phone-otp', subscription_views.public_send_new_salon_phone_otp, name="public_send_new_salon_phone_otp"),
    path('subscribe/new-salon/verify-phone-otp', subscription_views.public_verify_new_salon_phone_otp, name="public_verify_new_salon_phone_otp"),
    path('subscribe/payment', subscription_views.public_subscription_payment, name="public_subscription_payment"),
    path('subscribe/received', subscription_views.public_subscription_received, name="public_subscription_received"),

    path('', views.home, name="home"),
    path('login_user/', views.login_user, name="login"),
    path('forgot-password/', views.forgot_password_request, name="forgot_password"),
    path('forgot-password/verify/', views.verify_password_reset_otp, name="verify_password_reset_otp"),
    path('forgot-password/reset/', views.reset_password, name="reset_password"),
    path('local-login-as/<str:token>/', views.local_login_as, name="local_login_as"),
    path('members/login_user/', views.login_user),
    path('members/local-login-as/<str:token>/', views.local_login_as),
    path('members/login_user', views.login_user),
    path('logout_user/',views.logout_user, name="logout"),
    path('members/logout_user/', views.logout_user),
    path('members/logout_user', views.logout_user),
    path('subscriptions/', include('subscriptions.urls')),
    path('set_language/', set_language, name='set_language'),
    path('members/main/select_branch/<str:pk>', views.tenant_select_branch_compat),
    path('main/select_branch/<str:pk>', views.tenant_select_branch_compat),
    path('main/', include('main.urls')),
    path('notifications/', notification_views.notifications_page, name="notifications_page"),
    path('notifications/feed/', notification_views.notifications_feed, name="notifications_feed"),
    path('notifications/mark-read/', notification_views.notifications_mark_read, name="notifications_mark_read"),
    path('notifications/open/<int:pk>/', notification_views.notifications_open, name="notifications_open"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
