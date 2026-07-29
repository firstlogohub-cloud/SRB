from django.urls import path

from .views import (
    whatsapp_config_view,
    template_list_view,
    template_create_view,
    crm_dashboard_view,
    crm_segments_view,
    campaign_list_view,
    campaign_create_view,
    crm_settings_view,
    send_test_message_view,
    message_log_list_view,
    whatsapp_webhook_view,
)

app_name = "whatsapp_app"

urlpatterns = [
    path("config/", whatsapp_config_view, name="whatsapp_business_config"),
    path("templates/", template_list_view, name="template_list"),
    path("templates/create/", template_create_view, name="template_create"),
    path("crm/", crm_dashboard_view, name="crm_dashboard"),
    path("crm/segments/", crm_segments_view, name="crm_segments"),
    path("crm/campaigns/", campaign_list_view, name="campaign_list"),
    path("crm/campaigns/create/", campaign_create_view, name="campaign_create"),
    path("crm/settings/", crm_settings_view, name="crm_settings"),
    path("send-test/", send_test_message_view, name="send_test"),
    path("logs/", message_log_list_view, name="message_log_list"),
    path("webhook/", whatsapp_webhook_view, name="webhook"),
]
