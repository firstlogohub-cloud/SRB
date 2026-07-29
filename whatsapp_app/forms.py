from django import forms
from .models import (
    WhatsAppBusinessConfig,
    WhatsAppBusinessTemplate,
    WhatsAppCRMSettings,
    WhatsAppCampaign,
)
from django.utils.translation import gettext_lazy as _
from main.models import Customer, Branch
from .crm import ALL_CUSTOMERS_FILTER, CRM_CUSTOMER_FILTERS, get_crm_customers


class WhatsAppBusinessConfigForm(forms.ModelForm):
    class Meta:
        model = WhatsAppBusinessConfig
        fields = [
            "provider",
            "business_id",
            "phone_number_id",
            "access_token",
            "verify_token",
            "cartat_access_token",
            "cartat_text_endpoint",
            "is_active",
        ]

        widgets = {
            "provider": forms.Select(attrs={
                "class": "form-control",
            }),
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
            "cartat_access_token": forms.PasswordInput(attrs={
                "class": "form-control",
                "placeholder": _("Cartat Access Token"),
                "autocomplete": "new-password",
            }, render_value=True),
            "cartat_text_endpoint": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Cartat Text Endpoint"),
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

class SendBroadcastMessageFormLegacy(forms.Form):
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




class SendBroadcastMessageForm(forms.Form):
    template = forms.ModelChoiceField(
        queryset=WhatsAppBusinessTemplate.objects.none(),
        required=False,
        empty_label=_("Write a new message"),
        label=_("Template"),
        widget=forms.Select(attrs={
            "class": "form-control",
            "data-template-select": "true",
        }),
    )
    customers = forms.ModelMultipleChoiceField(
        queryset=Customer.objects.none(),
        widget=forms.SelectMultiple(attrs={
            "class": "form-control crm-native-customers",
            "data-native-customers": "true",
        }),
        label=_("Customers"),
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 6,
            "data-message-body": "true",
            "placeholder": _("Write your WhatsApp message here"),
        }),
        label=_("Message"),
    )
    save_as_template = forms.BooleanField(
        required=False,
        label=_("Save as template"),
        widget=forms.CheckboxInput(attrs={
            "class": "form-check-input",
            "data-save-template": "true",
        }),
    )
    template_name = forms.CharField(
        required=False,
        max_length=255,
        label=_("Template name"),
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("Example: Eid offer"),
            "data-template-name": "true",
        }),
    )

    def __init__(self, *args, branch_id=None, tenant=None, customer_filter=ALL_CUSTOMERS_FILTER, **kwargs):
        super().__init__(*args, **kwargs)

        if tenant is not None:
            self.fields["template"].queryset = WhatsAppBusinessTemplate.objects.filter(
                tenant=tenant
            ).order_by("-updated_at", "name")

        if branch_id is not None:
            branch = Branch.objects.get(id=branch_id)
            if customer_filter not in CRM_CUSTOMER_FILTERS:
                customer_filter = ALL_CUSTOMERS_FILTER
            self.fields["customers"].queryset = get_crm_customers(
                branch.id,
                customer_filter=customer_filter,
            )
            self.fields["customers"].label_from_instance = (
                lambda obj: f"{obj.name or _('Customer')} - {obj.phone}"
            )

    def clean(self):
        cleaned_data = super().clean()
        save_as_template = cleaned_data.get("save_as_template")
        template_name = (cleaned_data.get("template_name") or "").strip()
        if save_as_template and not template_name:
            self.add_error("template_name", _("Please enter a template name."))
        return cleaned_data


class WhatsAppCRMSettingsForm(forms.ModelForm):
    class Meta:
        model = WhatsAppCRMSettings
        fields = [
            "booking_confirmation_enabled",
            "booking_reminder_enabled",
            "booking_cancellation_enabled",
            "reminder_hours_before",
            "channel_whatsapp",
            "channel_sms",
            "after_visit_enabled",
            "after_visit_days",
            "after_visit_message",
            "inactive_enabled",
            "inactive_days",
            "inactive_message",
            "birthday_enabled",
            "birthday_message",
            "allow_promotional_messages",
            "max_messages_per_day",
            "quiet_hours_start",
            "quiet_hours_end",
            "respect_opt_out",
            "allow_otp",
            "allow_notifications",
            "allow_marketing",
        ]
        widgets = {
            "reminder_hours_before": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "after_visit_days": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "inactive_days": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "max_messages_per_day": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "quiet_hours_start": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "quiet_hours_end": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "after_visit_message": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "inactive_message": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "birthday_message": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({"class": "form-check-input", "role": "switch"})


class WhatsAppCampaignForm(forms.ModelForm):
    class Meta:
        model = WhatsAppCampaign
        fields = ["name", "segment", "message", "send_later", "scheduled_at"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": _("Campaign name")}),
            "segment": forms.Select(attrs={"class": "form-control"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 6, "placeholder": _("Campaign message")}),
            "send_later": forms.CheckboxInput(attrs={"class": "form-check-input", "role": "switch"}),
            "scheduled_at": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("send_later") and not cleaned_data.get("scheduled_at"):
            self.add_error("scheduled_at", _("Please choose campaign schedule time."))
        return cleaned_data
