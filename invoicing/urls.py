# invoicing/urls.py
from django.urls import path
from . import views



urlpatterns = [
    path("onboarding/", views.onboarding_view, name="onboarding"),
        # Status check (for debugging)
    path('onboarding/status/', views.onboarding_status, name='onboarding_status'),
    # Reset onboarding (for testing)
    path('onboarding/reset/', views.reset_onboarding, name='reset_onboarding'),
]
