import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Send a test WhatsApp template message through Meta Cloud API and print the response."

    def add_arguments(self, parser):
        parser.add_argument("phone", help="Recipient phone, for example 9665xxxxxxxx")
        parser.add_argument("--phone-number-id", default="", help="Meta Phone Number ID.")
        parser.add_argument("--access-token", default="", help="Meta access token.")
        parser.add_argument("--template", default="", help="Approved Meta template name.")
        parser.add_argument("--language", default="", help="Template language code, for example ar or en_US.")
        parser.add_argument(
            "--param",
            action="append",
            default=[],
            help="Template body parameter. Use it multiple times for {{1}}, {{2}}, etc.",
        )

    def handle(self, *args, **options):
        phone_number_id = options["phone_number_id"] or getattr(settings, "WHATSAPP_OTP_PHONE_NUMBER_ID", "")
        access_token = options["access_token"] or getattr(settings, "WHATSAPP_OTP_ACCESS_TOKEN", "")
        template_name = options["template"] or getattr(settings, "WHATSAPP_OTP_TEMPLATE_NAME", "password_reset_otp")
        language = options["language"] or getattr(settings, "WHATSAPP_OTP_TEMPLATE_LANGUAGE", "ar")

        if not phone_number_id:
            raise CommandError("Meta Phone Number ID is missing.")
        if not access_token:
            raise CommandError("Meta access token is missing.")
        if not template_name:
            raise CommandError("Meta template name is missing.")

        base_url = getattr(settings, "WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v22.0")
        endpoint = f"{base_url}/{phone_number_id}/messages"
        params = options["param"] or ["123456"]
        components = [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": str(param)} for param in params],
            }
        ] if params else []
        payload = {
            "messaging_product": "whatsapp",
            "to": "".join(ch for ch in options["phone"] if ch.isdigit()),
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
                "components": components,
            },
        }
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        response = requests.post(endpoint, json=payload, headers=headers, timeout=20)
        self.stdout.write(f"Endpoint: {endpoint}")
        self.stdout.write(f"To: {payload['to']}")
        self.stdout.write(f"Template: {template_name}")
        self.stdout.write(f"Language: {language}")
        self.stdout.write(f"HTTP status: {response.status_code}")
        self.stdout.write("Response:")
        self.stdout.write(response.text)

        if response.status_code >= 400:
            raise CommandError(response.text)
