import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from members.views import normalize_cartat_whatsapp_phone


class Command(BaseCommand):
    help = "Send a test WhatsApp message through Cartat and print the API response."

    def add_arguments(self, parser):
        parser.add_argument("phone", help="Recipient phone, for example 9665xxxxxxxx")
        parser.add_argument(
            "--message",
            default="SRB test OTP: 123456",
            help="Message body to send.",
        )

    def handle(self, *args, **options):
        token = getattr(settings, "CARTAT_ACCESS_TOKEN", "")
        endpoint = getattr(settings, "CARTAT_TEXT_ENDPOINT", "https://api.cartat.net/message/text")
        if not token:
            raise CommandError("CARTAT_ACCESS_TOKEN is not configured.")

        payload = {
            "number": normalize_cartat_whatsapp_phone(options["phone"]),
            "message": options["message"],
        }
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        response = requests.post(endpoint, json=payload, headers=headers, timeout=20)

        self.stdout.write(f"Endpoint: {endpoint}")
        self.stdout.write(f"To: {payload['number']}")
        self.stdout.write(f"HTTP status: {response.status_code}")
        self.stdout.write("Response:")
        self.stdout.write(response.text)
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code >= 400 or data.get("status") == "fail":
            raise CommandError(data.get("message") or response.text)
