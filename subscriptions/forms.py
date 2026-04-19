from django import forms
from django.forms import ModelForm

from members.models import Package
from django.utils.translation import gettext_lazy as _

class PackageForm(ModelForm):
    class Meta:
        model = Package
        fields = ['name', 'days', 'price']
        labels = {
            'name': _('Name'),
            'days': _('Days'),
            'price': _('Price'),
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'days': forms.NumberInput(attrs={'class': 'form-control', 'placeholder':_('Days'),'maxlength':10}),
            'price': forms.NumberInput(attrs={'step': '0.001','class': 'form-control', 'placeholder':_('Price'),'maxlength':10}),
            # 'branch_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }