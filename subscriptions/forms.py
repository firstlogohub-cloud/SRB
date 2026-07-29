from django import forms
from django.conf import settings
from django.forms import ModelForm

from members.models import Package
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from tenants.models import Salon
from .models import (
    SRBWhatsAppAutomation,
    SRBWhatsAppCampaign,
    SRBWhatsAppConfig,
    SRBWhatsAppNotificationLog,
    SRBWhatsAppTemplate,
    SRBWhatsAppTemplateCategory,
)
from .srb_whatsapp_errors import SRBWhatsAppError
from .srb_whatsapp_template_service import (
    extract_template_variables,
    validate_template_variables,
)

class PackageForm(ModelForm):
    class Meta:
        model = Package
        fields = [
            'name',
            'name_en',
            'plan_code',
            'access_level',
            'days',
            'price',
            'secondary_price',
            'short_description',
            'short_description_en',
            'badge_text',
            'badge_text_en',
            'features',
            'features_en',
            'cta_label',
            'cta_label_en',
            'show_on_picker',
            'is_featured',
            'sort_order',
        ]
        labels = {
            'name': _('Name'),
            'name_en': _('English name'),
            'plan_code': _('Plan code'),
            'access_level': _('Access level'),
            'days': _('Days'),
            'price': _('Monthly price'),
            'secondary_price': _('Secondary subscription price'),
            'short_description': _('Short description'),
            'short_description_en': _('English short description'),
            'badge_text': _('Card title'),
            'badge_text_en': _('English card title'),
            'features': _('Features'),
            'features_en': _('English features'),
            'cta_label': _('Button text'),
            'cta_label_en': _('English button text'),
            'show_on_picker': _('Show on package picker'),
            'is_featured': _('Featured package'),
            'sort_order': _('Sort order'),
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Name')}),
            'name_en': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Basic Package'}),
            'plan_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'basic, premium, offer-2026'}),
            'access_level': forms.Select(attrs={'class': 'form-control'}),
            'days': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': _('Days'), 'maxlength': 10}),
            'price': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'placeholder': _('Monthly price'), 'maxlength': 10}),
            'secondary_price': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'placeholder': _('Secondary subscription price'), 'maxlength': 10}),
            'short_description': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Short description')}),
            'short_description_en': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Core salon, branch, sales, and invoice management.'}),
            'badge_text': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Card title')}),
            'badge_text_en': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Basic Package'}),
            'features': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': _('Write one feature per line')}),
            'features_en': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': 'Write one English feature per line'}),
            'cta_label': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Subscribe')}),
            'cta_label_en': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Subscribe'}),
            'show_on_picker': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'sort_order': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
        }


class SRBWhatsAppConfigForm(ModelForm):
    class Meta:
        model = SRBWhatsAppConfig
        fields = ["cartat_access_token"]
        labels = {
            "cartat_access_token": _("API key"),
        }
        widgets = {
            "cartat_access_token": forms.PasswordInput(
                attrs={
                    "class": "form-control",
                    "autocomplete": "new-password",
                    "placeholder": _("Enter the Cartat API key"),
                },
                render_value=False,
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cartat_access_token"].required = not bool(
            getattr(self.instance, "cartat_access_token", "")
        )
        if (get_language() or "").startswith("ar"):
            self.fields["cartat_access_token"].label = "مفتاح API"
            self.fields["cartat_access_token"].widget.attrs["placeholder"] = (
                "أدخل مفتاح API الخاص بـ Cartat"
            )

    def clean_cartat_access_token(self):
        token = (self.cleaned_data.get("cartat_access_token") or "").strip()
        if token:
            return token
        existing_token = getattr(self.instance, "cartat_access_token", "")
        if existing_token:
            return existing_token
        raise forms.ValidationError(_("Enter the API key."))

    def save(self, commit=True):
        config = super().save(commit=False)
        config.provider = SRBWhatsAppConfig.PROVIDER_CARTAT
        config.cartat_text_endpoint = getattr(
            settings,
            "CARTAT_TEXT_ENDPOINT",
            "https://api.cartat.net/message/text",
        )
        config.default_country_code = getattr(
            settings, "WHATSAPP_OTP_DEFAULT_COUNTRY_CODE", "966"
        )
        config.support_phone = getattr(settings, "SUPPORT_WHATSAPP_NUMBER", "")
        config.is_active = True
        if commit:
            config.save()
        return config


class SRBWhatsAppNotificationForm(forms.Form):
    template = forms.ModelChoiceField(
        label=_("Template"),
        queryset=SRBWhatsAppTemplate.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
        help_text=_("Choose a saved template, or edit the message below before sending."),
    )
    notification_type = forms.ChoiceField(
        label=_("Notification type"),
        choices=SRBWhatsAppNotificationLog.TYPE_CHOICES,
        initial=SRBWhatsAppNotificationLog.TYPE_EXPIRED,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    days_before = forms.IntegerField(
        label=_("Days before expiry"),
        required=False,
        min_value=0,
        initial=3,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )
    salons = forms.ModelMultipleChoiceField(
        label=_("Salons"),
        queryset=Salon.objects.none(),
        required=True,
        widget=forms.SelectMultiple(attrs={"class": "form-control", "size": 8}),
        help_text=_("Select at least one salon. Use Select all only when you intend to message every matching salon."),
    )
    message_body = forms.CharField(
        label=_("Message"),
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        initial=_(
            "Hello {salon_name}, your subscription for {branch_name} expired on {expiry_date}. "
            "Please contact support or sales to learn about our latest subscriptions and discounts."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["salons"].queryset = Salon.objects.order_by("name")
        self.fields["salons"].label_from_instance = (
            lambda salon: f"{salon.name} — {salon.phone or 'بدون رقم'}"
        )
        self.fields["template"].queryset = SRBWhatsAppTemplate.objects.filter(is_active=True).order_by("notification_type", "name")
        apply_srb_whatsapp_form_language(self)

        choices = list(self.fields["notification_type"].choices)
        known_values = {value for value, _label in choices}
        custom_types = (
            SRBWhatsAppTemplate.objects.filter(is_active=True)
            .exclude(notification_type="")
            .values_list("notification_type", flat=True)
            .distinct()
        )
        for custom_type in custom_types:
            if custom_type not in known_values:
                choices.append((custom_type, custom_type))
                known_values.add(custom_type)
        self.fields["notification_type"].choices = choices


class SRBWhatsAppTemplateForm(ModelForm):
    notification_type = forms.CharField(
        label=_("Notification type"),
        max_length=80,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": _("Write any notification type"),
        }),
        help_text=_("Write the notification type or category freely."),
    )

    class Meta:
        model = SRBWhatsAppTemplate
        fields = [
            "name",
            "category",
            "notification_type",
            "usage_type",
            "body",
            "is_active",
        ]
        labels = {
            "name": _("Template name"),
            "category": _("Category"),
            "notification_type": _("Notification type"),
            "usage_type": _("Template usage"),
            "body": _("Message body"),
            "is_active": _("Active"),
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-control"}),
            "usage_type": forms.Select(attrs={"class": "form-control"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 7}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_srb_whatsapp_form_language(self)
        self.fields["category"].queryset = SRBWhatsAppTemplateCategory.objects.filter(
            is_active=True
        ).order_by("sort_order", "name")
        if (get_language() or "").startswith("ar"):
            self.fields["name"].widget.attrs["placeholder"] = "مثال: متابعة تجديد الاشتراك"
            self.fields["notification_type"].widget.attrs["placeholder"] = "مثال: متابعة عميل"
            self.fields["body"].widget.attrs["placeholder"] = "اكتب نص الرسالة هنا ويمكنك إضافة إيموجي"

    def clean_notification_type(self):
        value = (self.cleaned_data.get("notification_type") or "").strip()
        if not value:
            raise forms.ValidationError(_("This field is required."))
        return value

    def clean_body(self):
        body = self.cleaned_data.get("body") or ""
        try:
            validate_template_variables(body)
        except SRBWhatsAppError as exc:
            raise forms.ValidationError(str(exc))
        return body

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.variables = extract_template_variables(instance.body)
        if not instance.pk:
            instance.days_before = 0
            instance.auto_send = False
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class SRBWhatsAppTemplateCategoryForm(ModelForm):
    class Meta:
        model = SRBWhatsAppTemplateCategory
        fields = ["name", "slug", "sort_order", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "slug": forms.TextInput(attrs={"class": "form-control", "dir": "ltr"}),
            "sort_order": forms.NumberInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class SRBWhatsAppAutomationForm(ModelForm):
    class Meta:
        model = SRBWhatsAppAutomation
        fields = [
            "name",
            "event",
            "template",
            "days_before",
            "send_date",
            "send_time",
            "audience_type",
            "target_salons",
            "is_active",
            "auto_send",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "event": forms.Select(attrs={"class": "form-control"}),
            "template": forms.Select(attrs={"class": "form-control"}),
            "days_before": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "send_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={
                    "class": "form-control srb-wa-date-picker",
                    "type": "text",
                    "autocomplete": "off",
                    "placeholder": _("Choose date"),
                },
            ),
            "send_time": forms.TimeInput(
                format="%H:%M",
                attrs={
                    "class": "form-control srb-wa-time-picker",
                    "type": "text",
                    "autocomplete": "off",
                    "placeholder": _("Choose time"),
                },
            ),
            "audience_type": forms.Select(attrs={"class": "form-control"}),
            "target_salons": forms.SelectMultiple(attrs={"class": "form-control", "size": 8}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "auto_send": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        labels = {
            "name": _("Name"),
            "event": _("Event"),
            "template": _("Template"),
            "days_before": _("Days before"),
            "send_date": _("Send date"),
            "send_time": _("Send time"),
            "audience_type": _("Audience type"),
            "target_salons": _("Target salons"),
            "is_active": _("Is active"),
            "auto_send": _("Auto send"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_srb_whatsapp_form_language(self)
        self.fields["template"].queryset = SRBWhatsAppTemplate.objects.filter(
            is_active=True,
            is_deleted=False,
            usage_type=SRBWhatsAppTemplate.USAGE_AUTOMATION,
        ).order_by("name")
        self.fields["target_salons"].queryset = Salon.objects.exclude(
            schema_name="public"
        ).order_by("name")
        self.fields["target_salons"].required = False

    def clean(self):
        cleaned = super().clean()
        event = cleaned.get("event")
        if event not in {
            SRBWhatsAppAutomation.EVENT_EXPIRING,
            SRBWhatsAppAutomation.EVENT_EXPIRED,
        }:
            cleaned["days_before"] = 0
        if (
            cleaned.get("audience_type") == SRBWhatsAppAutomation.AUDIENCE_SELECTED_SALONS
            and not cleaned.get("target_salons")
        ):
            self.add_error("target_salons", _("Select at least one salon."))
        return cleaned


class SRBWhatsAppCampaignForm(forms.Form):
    name = forms.CharField(
        label=_("Campaign name"),
        max_length=160,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    message_type = forms.ChoiceField(
        label=_("Message type"),
        choices=SRBWhatsAppCampaign.TYPE_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    template = forms.ModelChoiceField(
        label=_("Template"),
        queryset=SRBWhatsAppTemplate.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    message_body = forms.CharField(
        label=_("Message"),
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 7}),
    )
    salon_ids = forms.CharField(required=False, widget=forms.HiddenInput())
    all_salons = forms.BooleanField(required=False, widget=forms.HiddenInput())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_srb_whatsapp_form_language(self)
        self.fields["template"].queryset = SRBWhatsAppTemplate.objects.filter(
            is_active=True,
            is_deleted=False,
            usage_type=SRBWhatsAppTemplate.USAGE_MANUAL,
        ).order_by("name")

    def clean_message_body(self):
        body = self.cleaned_data.get("message_body") or ""
        try:
            validate_template_variables(body)
        except SRBWhatsAppError as exc:
            raise forms.ValidationError(str(exc))
        return body

    def clean_salon_ids(self):
        raw = self.cleaned_data.get("salon_ids") or ""
        ids = []
        for value in raw.split(","):
            value = value.strip()
            if not value:
                continue
            if not value.isdigit():
                raise forms.ValidationError(_("Invalid salon selection."))
            ids.append(int(value))
        return list(dict.fromkeys(ids))

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("all_salons"):
            cleaned["salon_ids"] = list(
                Salon.objects.exclude(schema_name="public").values_list("id", flat=True)
            )
        if not cleaned.get("salon_ids"):
            self.add_error("salon_ids", _("Select at least one salon."))
        return cleaned


class SRBWhatsAppTestSendForm(forms.Form):
    phone = forms.CharField(
        label=_("WhatsApp number"),
        max_length=30,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    sample_salon_name = forms.CharField(
        label=_("Sample salon name"),
        initial="SRB Test Salon",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    message_body = forms.CharField(
        label=_("Message body"),
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 7}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_srb_whatsapp_form_language(self)

    def clean_message_body(self):
        body = self.cleaned_data.get("message_body") or ""
        try:
            validate_template_variables(body)
        except SRBWhatsAppError as exc:
            raise forms.ValidationError(str(exc))
        return body


class SRBWhatsAppLogFilterForm(forms.Form):
    salon = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    phone = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    notification_type = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", _("All statuses"))] + list(SRBWhatsAppNotificationLog.STATUS_CHOICES),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "class": "form-control srb-wa-date-picker",
                "type": "text",
                "autocomplete": "off",
                "placeholder": _("Choose date"),
            },
        ),
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "class": "form-control srb-wa-date-picker",
                "type": "text",
                "autocomplete": "off",
                "placeholder": _("Choose date"),
            },
        ),
    )


def srb_whatsapp_type_choices():
    if (get_language() or "").startswith("ar"):
        return [
            (SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION, "اشتراك جديد"),
            (SRBWhatsAppNotificationLog.TYPE_EXPIRED, "انتهاء الاشتراك"),
            (SRBWhatsAppNotificationLog.TYPE_EXPIRING_SOON, "قرب انتهاء الاشتراك"),
            (SRBWhatsAppNotificationLog.TYPE_MANUAL, "رسالة يدوية"),
        ]

    return [
        (SRBWhatsAppNotificationLog.TYPE_NEW_SUBSCRIPTION, "New subscription"),
        (SRBWhatsAppNotificationLog.TYPE_EXPIRED, "Expired subscription"),
        (SRBWhatsAppNotificationLog.TYPE_EXPIRING_SOON, "Expiring soon"),
        (SRBWhatsAppNotificationLog.TYPE_MANUAL, "Manual message"),
    ]


def apply_srb_whatsapp_form_language(form):
    arabic = (get_language() or "").startswith("ar")

    if "notification_type" in form.fields and isinstance(form.fields["notification_type"], forms.ChoiceField):
        form.fields["notification_type"].choices = srb_whatsapp_type_choices()

    if not arabic:
        return

    labels = {
        "template": "القالب",
        "notification_type": "نوع / تصنيف القالب",
        "days_before": "الأيام قبل انتهاء الاشتراك",
        "salons": "الصالونات",
        "message_body": "محتوى الرسالة",
        "name": "اسم القالب",
        "body": "محتوى الرسالة",
        "auto_send": "إرسال تلقائي",
        "is_active": "متاح للاستخدام",
    }
    help_texts = {
        "template": "اختر قالبًا محفوظًا، أو عدّل الرسالة قبل الإرسال.",
        "salons": "اتركها فارغة لاستخدام كل الصالونات المطابقة.",
        "notification_type": "اكتب نوع الإشعار بحرية حسب احتياجك، مثل: متابعة عميل، عرض تسويقي، تجديد، تنبيه دعم.",
    }

    for field_name, label in labels.items():
        if field_name in form.fields:
            form.fields[field_name].label = label

    for field_name, help_text in help_texts.items():
        if field_name in form.fields:
            form.fields[field_name].help_text = help_text

    final_arabic_labels = {
        "name": "الاسم",
        "event": "الحدث",
        "template": "القالب",
        "category": "التصنيف",
        "notification_type": "نوع / تصنيف القالب",
        "usage_type": "استخدام القالب",
        "days_before": "عدد الأيام قبل الحدث",
        "send_date": "تاريخ الإرسال",
        "send_time": "وقت الإرسال",
        "audience_type": "نوع الجمهور",
        "target_salons": "الصالونات المستهدفة",
        "salons": "الصالونات",
        "message_type": "نوع الرسالة",
        "message_body": "محتوى الرسالة",
        "body": "محتوى الرسالة",
        "auto_send": "الإرسال التلقائي",
        "is_active": "الحالة مفعّلة",
        "phone": "رقم واتساب",
        "sample_salon_name": "اسم صالون تجريبي",
    }
    for field_name, label in final_arabic_labels.items():
        if field_name in form.fields:
            form.fields[field_name].label = label

    if "salons" in form.fields:
        form.fields["salons"].help_text = "اختر صالونًا واحدًا على الأقل. استخدم اختيار الكل فقط عند الرغبة في إرسال جماعي."
