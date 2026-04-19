# invoicing/forms.py
from django import forms


class OtpForm(forms.Form):
    otp = forms.CharField(
        max_length=6,
        label="Fatoora OTP",
        widget=forms.TextInput(attrs={"class": "form-control text-center","placeholder": "xxxxxx"}),
    )
