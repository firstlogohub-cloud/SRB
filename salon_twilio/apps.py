from django.apps import AppConfig


class SalonTwilioConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "salon_twilio"

    def ready(self):
        import salon_twilio.signals  # noqa
