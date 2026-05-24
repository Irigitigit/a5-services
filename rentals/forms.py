from django import forms
from django.forms import inlineformset_factory

from core.forms import CustomerLookupForm, PaymentForm  # noqa: F401 — re-exported for views

from .models import TentType, RentalOrder, RentalLineItem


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


_INPUT = (
    'w-full border border-slate-200 dark:border-slate-600 rounded-lg px-4 py-2.5 text-sm '
    'bg-white dark:bg-slate-700 text-slate-900 dark:text-white '
    'focus:outline-none focus:ring-2 focus:ring-primary-400 transition'
)


class RentalOrderForm(forms.ModelForm):
    class Meta:
        model   = RentalOrder
        fields  = ['date_out', 'date_due', 'deposit_amount']
        widgets = {
            'date_out':       forms.DateInput(attrs={'type': 'date', 'class': _INPUT}),
            'date_due':       forms.DateInput(attrs={'type': 'date', 'class': _INPUT}),
            'deposit_amount': forms.NumberInput(attrs={'class': _INPUT, 'min': '0', 'step': '0.01'}),
        }
        labels = {
            'deposit_amount': 'Deposit Amount (₱)',
        }


class RentalLineItemForm(forms.ModelForm):
    class Meta:
        model  = RentalLineItem
        fields = ['tent_type', 'quantity', 'daily_rate', 'days']
        labels = {
            'daily_rate': 'Rate/day (₱)',
        }


RentalLineItemFormSet = inlineformset_factory(
    RentalOrder,
    RentalLineItem,
    form=RentalLineItemForm,
    extra=5,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
