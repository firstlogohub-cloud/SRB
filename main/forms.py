from email.policy import default
from django.contrib.auth.models import Group
from django.forms import ModelForm, widgets
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.core.validators import MaxLengthValidator
from django import forms
from members.models import CustomUser
from django.contrib.auth.forms import UserCreationForm
from tenants.models import Salon
from django.core.exceptions import ValidationError

# from members.models import CustomUser
from .models import Deduction, Employee, Branch, Image, Product, Provider, Purchase, Service, Customer, IncidentalProduct, ServiceProvider,GeneralExpensesItem


class EmployeeForm(ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user')
        # self.user = user
        super(EmployeeForm, self).__init__(*args, **kwargs)
        # self.fields['branch'].queryset = Branch.objects.filter(customuser=user) #get only branches related to current logged in user
    class Meta:
        model = Employee
        fields = ['name', 'id_number', 'id_expiration', 'health_card','health_card_expiration','position','deal_type','salary','commission_type','fixed_commission','daily_commission','monthly_commission','daily_target','monthly_target','total_income_target','total_income_commission','id_cost','health_card_cost','insurance_cost','cost_responsible','status']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'id_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('id_number')}),
            'id_expiration': forms.DateInput(
                attrs={'class': 'form-control', 
               'placeholder': 'Select a date',
               'type': 'date',
              }),
            'health_card': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('health_card')}),
            'health_card_expiration': forms.DateInput(
                attrs={'class': 'form-control', 
               'placeholder': 'Select a date',
               'type': 'date'
              }),

            'position': forms.Select(attrs={'class': 'form-control'}),
            'deal_type': forms.Select(attrs={'class': 'form-control'}),
            'salary': forms.NumberInput(attrs={'class': 'form-control'}),
            'commission_type': forms.Select(attrs={'class': 'form-control'}),
            'fixed_commission': forms.NumberInput(attrs={'class': 'form-control'}),
            'daily_commission': forms.NumberInput(attrs={'class': 'form-control'}),
            'monthly_commission': forms.NumberInput(attrs={'class': 'form-control'}),
            'daily_target': forms.NumberInput(attrs={'class': 'form-control'}),
            'monthly_target': forms.NumberInput(attrs={'class': 'form-control'}),
            # 'product_sale_commission': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_income_target': forms.NumberInput(attrs={'class': 'form-control'}),
            'total_income_commission': forms.NumberInput(attrs={'class': 'form-control'}),
            'id_cost': forms.NumberInput(attrs={'class': 'form-control'}),
            'health_card_cost': forms.NumberInput(attrs={'class': 'form-control'}),
            'insurance_cost': forms.NumberInput(attrs={'class': 'form-control'}),
            'cost_responsible': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            # 'branch_id': forms.Select(attrs={'class': 'form-control'}),
            # 'branch_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }



class ServiceForm(ModelForm):
    image = forms.ModelChoiceField(
        queryset=Image.objects.all(),
        widget=widgets.Select(attrs={'class': 'form-control'}),
    )
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user')
        # self.user = user
        super(ServiceForm, self).__init__(*args, **kwargs)
        # self.fields['branch'].queryset = Branch.objects.filter(customuser=user) #get only branches related to current logged in user

    class Meta:
        model = Service
        fields = ['name','image', 'price']
        widgets = {
            'name': forms.Select(attrs={'class': 'form-control'}),
            # 'image': forms.ModelFormOptions
            'price': forms.NumberInput(attrs={'class': 'form-control'}),
            # 'branch_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }

class ProductForm(ModelForm):
    def __init__(self, *args, **kwargs):
        # user = kwargs.pop('user')
        super(ProductForm, self).__init__(*args, **kwargs)
        # self.fields['branch'].queryset = Branch.objects.filter(customuser=user) #get only branches related to current logged in user
    class Meta:
        model = Product
        fields = ['name', 'image','unit_type','carton_items_count','purchase_price','sale_price']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'image': forms.ClearableFileInput(),
            'unit_type': forms.Select(attrs={'class': 'form-control'}),
            'carton_items_count': forms.NumberInput(attrs={'class': 'form-control'}),
            'purchase_price': forms.NumberInput(attrs={'class': 'form-control'}),
            'sale_price': forms.NumberInput(attrs={'class': 'form-control'}),
            # 'branch_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }

class IncidentalProductForm(ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user')
        super(IncidentalProductForm, self).__init__(*args, **kwargs)
        # self.fields['branch'].queryset = Branch.objects.filter(customuser=user) #get only branches related to current logged in user
    class Meta:
        model = IncidentalProduct
        fields = ['name','sale_price']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'sale_price': forms.NumberInput(attrs={'class': 'form-control'}),
        }


class CustomerForm(ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user')
        super(CustomerForm, self).__init__(*args, **kwargs)
        # self.fields['branch'].queryset = Branch.objects.filter(customuser=user) #get only branches related to current logged in user
        if (get_language() or "").startswith("ar"):
            self.fields['name'].label = 'الاسم'
            self.fields['phone'].label = 'رقم الجوال'
            self.fields['gender'].label = 'الجنس'
            self.fields['birth_date'].label = 'تاريخ الميلاد'
            self.fields['customer_level'].label = 'مستوى العميل'
            self.fields['tags'].label = 'التصنيفات'
            self.fields['notes'].label = 'الملاحظات'
            self.fields['whatsapp_opt_out'].label = 'لا ترسل رسائل تسويقية'
            self.fields['customer_level'].choices = [
                (Customer.REGULAR, 'عميل عادي'),
                (Customer.VIP, 'عميل مميز'),
                (Customer.FOLLOW_UP, 'يحتاج متابعة'),
            ]
            self.fields['name'].widget.attrs['placeholder'] = 'الاسم'
            self.fields['phone'].widget.attrs['placeholder'] = 'رقم الجوال'
            self.fields['tags'].widget.attrs['placeholder'] = 'عميل مميز، صبغة شعر، متابعة'
            self.fields['notes'].widget.attrs['placeholder'] = 'ملاحظات وتفضيلات العميل'
        else:
            self.fields['name'].label = 'Name'
            self.fields['phone'].label = 'Phone'
            self.fields['gender'].label = 'Gender'
            self.fields['birth_date'].label = 'Birth date'
            self.fields['customer_level'].label = 'Customer level'
            self.fields['tags'].label = 'Tags'
            self.fields['notes'].label = 'Notes'
            self.fields['whatsapp_opt_out'].label = 'Do not send marketing WhatsApp messages'
            self.fields['customer_level'].choices = [
                (Customer.REGULAR, 'Regular'),
                (Customer.VIP, 'VIP'),
                (Customer.FOLLOW_UP, 'Needs follow-up'),
            ]
    class Meta:
        model = Customer
        fields = ['name', 'phone', 'gender', 'birth_date', 'customer_level', 'tags', 'notes', 'whatsapp_opt_out']
        labels = {
            'name': _('Name'),
            'phone': _('phone'),
            'gender': _('gender'),
            'birth_date': _('birth date'),
            'customer_level': _('customer level'),
            'tags': _('tags'),
            'notes': _('notes'),
            'whatsapp_opt_out': _('do not send marketing WhatsApp messages'),
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('phone'),'maxlength':14}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'birth_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'customer_level': forms.Select(attrs={'class': 'form-control'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('VIP, Hair Color, Follow-up')}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': _('Customer preferences and notes')}),
            'whatsapp_opt_out': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            # 'branch_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }

class ProviderForm(ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user')
        super(ProviderForm, self).__init__(*args, **kwargs)
        # self.fields['salon'].queryset = Salon.objects.filter(customuser=user) #get only salons related to current logged in user
    class Meta:
        model = Provider
        fields = ['name', 'phone', 'tax_number']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('phone'),'maxlength':'10'}),
            'tax_number': forms.NumberInput(attrs={'class': 'form-control','maxlength':'15'}),
            # 'salon_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }


class CreateUserForm(UserCreationForm):
    email = forms.CharField(
        label=_('email'),
        widget=forms.TextInput(attrs={'class':'form-control', 'type':'email', 'placeholder':_('email')}),
    )

    username = forms.CharField(
        label=_('username'),
        widget=forms.TextInput(attrs={'class':'form-control', 'type':'text', 'placeholder':_('username')}),
    )

    password1 = forms.CharField(
        label=_('password'),
        widget=forms.PasswordInput(attrs={'class':'form-control', 'type':'password', 'placeholder':_('password')}),required=False,
    )
    password2 = forms.CharField(
        label=_('password confirmation'),
        widget=forms.PasswordInput(attrs={'class':'form-control', 'type':'password', 'placeholder':_('password confirmation')}),required=False,
    )

    # groups = forms.ModelChoiceField(
    #     label=_('group'),
    #     queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
    # def __init__(self, *args, **kwargs):
    #     # user = kwargs.pop('user')
    #     # self.user = user
    #     super(CreateUserForm, self).__init__(*args, **kwargs)
    #     self.fields['groups'].queryset = Group.objects.exclude(name='admin')

    class Meta:

        model = CustomUser
        fields = ['first_name','last_name', 'email','username','password1','password2']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('first name')}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('last name')}),
            # 'email': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('email')}),
            # 'username': forms.TextInput(label=_('username'),attrs={'class': 'form-control', 'placeholder':_('username')}),
            # 'password1':forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder':_('password')})),
            # 'password2':forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder':_('password confirmation')})),
            # 'group': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }

class ServiceProviderForm(ModelForm):
    def __init__(self, *args, **kwargs):
        super(ServiceProviderForm, self).__init__(*args, **kwargs)
        # self.fields['salon'].queryset = Salon.objects.filter(customuser=user) #get only salons related to current logged in user
    class Meta:
        model = ServiceProvider
        fields = ['name', 'tax_status', 'tax_number']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'tax_status': forms.CheckboxInput(attrs={'type': 'checkbox'}),
            'tax_number': forms.NumberInput(attrs={'class': 'form-control'}),
            # 'salon_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }

class GeneralExpensesItemForm(ModelForm):
    def __init__(self, *args, **kwargs):
        # user = kwargs.pop('user')
        super(GeneralExpensesItemForm, self).__init__(*args, **kwargs)
        # self.fields['branch'].queryset = Branch.objects.filter(customuser=user) #get only branches related to current logged in user
    class Meta:
        model = GeneralExpensesItem
        fields = ['name', 'tax_status']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder':_('Name')}),
            'tax_status': forms.CheckboxInput(attrs={'type': 'checkbox'}),
            # 'branch_id': forms.ModelChoiceField(queryset=None, widget=forms.Select(attrs={'class': 'form-control'}), required=True)
        }



class SalonUpdateForm(forms.ModelForm):

    class Meta:
        model = Salon
        fields = ["name", "logo", "tax_status", "tax_number", "cr_number", "phone"]

        widgets={
            "name": forms.TextInput(attrs={ "class": "form-control", "placeholder": _("Salon name"), }),
            "logo": forms.ClearableFileInput(attrs={ "class": "form-control", "accept": "image/*", }),
            "tax_status": forms.CheckboxInput(attrs={ "class": "form-check-input", "role": "switch", "id": "taxStatusSwitch", }),
            "tax_number": forms.TextInput(attrs={ "class": "form-control", "placeholder": _("VAT Number (15 digits)"), }),
            "cr_number": forms.TextInput(attrs={ "class": "form-control", "placeholder": _("CR Number (10 digits)"), }),
            "phone": forms.TextInput(attrs={ "class": "form-control", "placeholder": _("Phone Number"), }),
        }

    def clean_tax_number(self):
        vat = self.cleaned_data.get("tax_number")

        if vat:
            if not vat.isdigit():
                raise ValidationError(_("VAT number must contain digits only."))
            if len(vat) != 15:
                raise ValidationError(_("VAT number must be exactly 15 digits."))

        return vat

    def clean_cr_number(self):
        cr = self.cleaned_data.get("cr_number")

        if cr:
            if not cr.isdigit():
                raise ValidationError(_("CR number must contain digits only."))
            if len(cr) != 10:
                raise ValidationError(_("CR number must be exactly 10 digits."))

        return cr

    def clean_phone(self):
        phone = self.cleaned_data.get("phone")

        if phone:
            if not phone.isdigit():
                raise ValidationError(_("Phone number must contain digits only."))
            if len(phone) < 6 or len(phone) > 20:
                raise ValidationError(_("Phone number must be between 6 and 20 digits."))

        return phone
    

from django import forms
from .models import Branch

class BranchUpdateForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = [
            "street_name",
            "building_number",
            "city_name",
            "postal_code",
            "city_subdivision",
        ]

        widgets = {
            "street_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Street Name"),
            }),
            "building_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Building Number (4 digits)"),
            }),
            "city_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("City Name"),
            }),
            "postal_code": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("Postal Code (5 digits)"),
            }),
            "city_subdivision": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": _("District (optional)"),
            }),
        }

    # -----------------------------
    # Validation
    # -----------------------------
    def clean_building_number(self):
        bn = self.cleaned_data.get("building_number")
        if bn and (not bn.isdigit() or len(bn) != 4):
            raise forms.ValidationError(_("Building number must be exactly 4 digits."))
        return bn

    def clean_postal_code(self):
        pc = self.cleaned_data.get("postal_code")
        if pc and (not pc.isdigit() or len(pc) != 5):
            raise forms.ValidationError(_("Postal code must be exactly 5 digits."))
        return pc

