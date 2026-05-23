from django import forms

from .models import TentType


class TentTypeForm(forms.ModelForm):
    class Meta:
        model  = TentType
        fields = ['name', 'description', 'total_units', 'default_daily_rate', 'default_deposit']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }
        labels = {
            'default_daily_rate': 'Default Daily Rate (₱)',
            'default_deposit':    'Default Deposit (₱)',
        }
