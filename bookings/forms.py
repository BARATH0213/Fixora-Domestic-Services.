from django import forms
from django.utils import timezone

from accounts.forms import clean_phone_number

from .models import Booking


class BookingForm(forms.ModelForm):
    """Customer form to book a domestic service with date, time, and address."""

    class Meta:
        model = Booking
        fields = ('booking_date', 'booking_time', 'customer_name', 'contact_phone', 'service_address', 'notes')
        widgets = {
            'booking_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'booking_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'customer_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name'}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+91 9876543210'}),
            'service_address': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'House/Flat no., street, landmark, city'}
            ),
            'notes': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Any specific issue or instructions (optional)'}
            ),
        }

    def clean_booking_date(self):
        booking_date = self.cleaned_data.get('booking_date')
        if booking_date and booking_date < timezone.localdate():
            raise forms.ValidationError('Booking date cannot be in the past.')
        return booking_date

    def clean_contact_phone(self):
        return clean_phone_number(self.cleaned_data.get('contact_phone'))

    def clean_service_address(self):
        address = (self.cleaned_data.get('service_address') or '').strip()
        if len(address) < 5:
            raise forms.ValidationError('Please provide a complete service address.')
        return address
