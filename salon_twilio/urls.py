from django.urls import path
from . import views

app_name = "salon_twilio"

urlpatterns = [
    path("config/", views.twilio_config_view, name="twilio_config"),
    path("bulk-text/", views.bulk_text_message_view, name="bulk_text_message"),
]
