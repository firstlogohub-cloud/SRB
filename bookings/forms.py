from django import forms  
from members.models import CustomUser
class BookingCustomerRegistration(forms.ModelForm):  
    class Meta:  
        model = CustomUser 
        fields = ['password', 'email','phone']