from django import forms
from django.utils.translation import gettext_lazy as _
from .models import TwilioWhatsAppConfig
from main.models import Customer


class TwilioWhatsAppConfigForm(forms.ModelForm):
    class Meta:
        model = TwilioWhatsAppConfig
        fields = [
            "account_sid",
            "auth_token",
            "from_whatsapp_number",
            "is_active",
        ]

        widgets = {
            "account_sid": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Twilio Account SID"),
            }),
            "auth_token": forms.PasswordInput(attrs={
                "class": "form-control",
                "placeholder": _("Twilio Auth Token"),
                "autocomplete": "new-password",
                "render_value": True,
            }),
            "from_whatsapp_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("WhatsApp Number (e.g. +9665xxxxxxx)"),
            }),
            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input",
            }),
        }

    # -----------------------------
    # Validation
    # -----------------------------
    def clean_from_whatsapp_number(self):
        number = self.cleaned_data.get("from_whatsapp_number")

        if number:
            if not number.startswith("+"):
                raise forms.ValidationError(_("WhatsApp number must start with + and include country code."))

            digits = number.replace("+", "")
            if not digits.isdigit():
                raise forms.ValidationError(_("WhatsApp number must contain digits only after +."))

            if len(digits) < 10:
                raise forms.ValidationError(_("WhatsApp number is too short."))

        return number

class BulkWhatsAppTextForm(forms.Form):
    customers = forms.ModelMultipleChoiceField(
        queryset=Customer.objects.none(),
        widget=forms.SelectMultiple(attrs={
            "class": "form-control",
            "size": "8",
        }),
        label=_("Select Customers"),
    )

    message_body = forms.CharField(
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "placeholder": _("Write your WhatsApp message here..."),
            "rows": 4,
        }),
        label=_("Message Body"),
    )

    def __init__(self, *args, **kwargs):
        tenant = kwargs.pop("tenant", None)
        super().__init__(*args, **kwargs)

        if tenant is not None:
            # If Customer is schema-based, .all() is enough
            self.fields["customers"].queryset = Customer.objects.all()
