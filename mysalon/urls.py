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

urlpatterns = [
    path('admin/clearcache/', include('clearcache.urls')),
    path('khalifa_admin/', admin.site.urls),
    path('', include('main.urls')),
    url('', include('pwa.urls')),
    path('members/', include('django.contrib.auth.urls')),
    path('members/', include('members.urls')),
    path('i18n/', include('django.conf.urls.i18n')),
    path('bookings/', include('bookings.urls')),
    path('subscriptions/', include('subscriptions.urls')),
    path("invoicing/", include("invoicing.urls")),
    path("ai/", include("tenant_ai.urls", namespace="tenant_ai")),
    path("twilio/", include("salon_twilio.urls", namespace="salon_twilio")),
    path("whatsapp/", include("whatsapp_app.urls", namespace="whatsapp_app")),
    # path(r'^i18n/', include('django.conf.urls.i18n')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


admin.site.site_header = "Salon management"


