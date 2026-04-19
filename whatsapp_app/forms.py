from django import forms
from .models import WhatsAppBusinessConfig, WhatsAppBusinessTemplate
from django.utils.translation import gettext_lazy as _
from main.models import Customer, Branch


class WhatsAppBusinessConfigForm(forms.ModelForm):
    class Meta:
        model = WhatsAppBusinessConfig
        fields = [
            "business_id",
            "phone_number_id",
            "access_token",
            "verify_token",
            "is_active",
        ]

        widgets = {
            "business_id": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("WhatsApp Business Account ID (WABA ID)"),
            }),
            "phone_number_id": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Phone Number ID"),
            }),
            "access_token": forms.PasswordInput(attrs={
                "class": "form-control",
                "placeholder": _("Access Token"),
                "autocomplete": "new-password",
            }, render_value=True),
            "verify_token": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Webhook Verify Token"),
            }),
            "is_active": forms.CheckboxInput(attrs={ "class": "form-check-input", "role": "switch", "id": "activeStatusSwitch", }),
            # is_active will be rendered as a switch in the template
        }


class WhatsAppTemplateForm(forms.ModelForm):
    class Meta:
        model = WhatsAppBusinessTemplate
        fields = [
            "name",
            "language",
            "category",
            "body",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Template Name (e.g. appointment_reminder)"),
            }),
            "language": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Language Code (e.g. ar, en_US)"),
            }),
            "category": forms.Select(attrs={
                "class": "form-select",
            }),
            "body": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": _("Template body with placeholders like {{1}}, {{2}}, ..."),
            }),
        }

    # ----------------------------------------------------
    # Duplicate name validation (per tenant)
    # ----------------------------------------------------
    def __init__(self, *args, **kwargs):
        self.tenant = kwargs.pop("tenant", None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        name = cleaned_data.get("name")
        language = cleaned_data.get("language")

        if not name or not language or not self.tenant:
            return cleaned_data

        # Check for duplicates
        exists = WhatsAppBusinessTemplate.objects.filter(
            tenant=self.tenant,
            name=name,
            language=language,
        )

        # Exclude current instance when editing
        if self.instance.pk:
            exists = exists.exclude(pk=self.instance.pk)

        if exists.exists():
            raise forms.ValidationError(
                _("A template with this name and language already exists for this salon.")
            )

        return cleaned_data



class SendTestMessageForm(forms.Form):
    to_phone = forms.CharField(
        label=_("Recipient phone (with country code)"),
        max_length=20,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("e.g. 9665XXXXXXXX"),
        })
    )

    template = forms.ModelChoiceField(
        queryset=WhatsAppBusinessTemplate.objects.none(),
        label=_("Template"),
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    # Template variables {{1}}, {{2}}, ...
    body_param_1 = forms.CharField(
        required=False,
        label=_("{{1}}"),
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("Value for {{1}}"),
        })
    )
    body_param_2 = forms.CharField(
        required=False,
        label=_("{{2}}"),
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("Value for {{2}}"),
        })
    )
    body_param_3 = forms.CharField(
        required=False,
        label=_("{{3}}"),
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("Value for {{3}}"),
        })
    )
    body_param_4 = forms.CharField(
        required=False,
        label=_("{{4}}"),
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("Value for {{4}}"),
        })
    )

    def __init__(self, *args, **kwargs):
        tenant = kwargs.pop("tenant", None)
        super().__init__(*args, **kwargs)

        if tenant is not None:
            self.fields["template"].queryset = WhatsAppBusinessTemplate.objects.filter(tenant=tenant)

class SendBroadcastMessageForm(forms.Form):
    customers = forms.ModelMultipleChoiceField(
    queryset=Customer.objects.none(),
    
    widget=forms.SelectMultiple(attrs={
        "class": "form-control with-search",
        "placeholder": _("Select Customers")
    }),
    label=_("Customers"),
)
    message = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        label=_("Message"),
    )

    def __init__(self, *args, branch_id=None, **kwargs):
        super().__init__(*args, **kwargs)

        if branch_id is not None:
            branch=Branch.objects.get(id=branch_id)
            self.fields["customers"].queryset = Customer.objects.filter(
                branch=branch
            )
        # Make search work with phone numbers 
            self.fields["customers"].label_from_instance = ( lambda obj: f"{obj.name} — {obj.phone}" )



