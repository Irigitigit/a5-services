from django import forms

from .models import Inquiry

_INPUT = 'mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm'


class InquiryForm(forms.ModelForm):
    class Meta:
        model  = Inquiry
        fields = ['name', 'phone', 'email', 'service_interested', 'message']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': _INPUT,
                'placeholder': 'Your name',
            }),
            'phone': forms.TextInput(attrs={
                'class': _INPUT,
                'placeholder': '09XX-XXX-XXXX',
            }),
            'email': forms.EmailInput(attrs={
                'class': _INPUT,
                'placeholder': 'your@email.com (optional)',
            }),
            'service_interested': forms.Select(attrs={
                'class': _INPUT,
            }),
            'message': forms.Textarea(attrs={
                'class': _INPUT,
                'rows': 4,
                'placeholder': 'Tell us what you need…',
            }),
        }
