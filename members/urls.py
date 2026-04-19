from django.urls import path, include
from django.conf.urls.i18n import set_language
from . import views
from django.conf import settings
from django.conf.urls.static import static
urlpatterns = [
    path('', views.home, name="home"),
    path('login_user/', views.login_user, name="login"),
    path('logout_user/',views.logout_user, name="logout"),
    path('subscriptions/', include('subscriptions.urls')),
    path('set_language/', set_language, name='set_language'),
    path('main/', include('main.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)