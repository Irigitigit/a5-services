from django import forms

from .models import Payment

_INPUT = (
    'w-full border border-slate-200 dark:border-slate-600 rounded-lg px-4 py-2.5 text-sm '
    'bg-white dark:bg-slate-700 text-slate-900 dark:text-white '
    'focus:outline-none focus:ring-2 focus:ring-primary-400 transition'
)


class CustomerLookupForm(forms.Form):
    """Find or create a customer by phone number.

    Used by POS views so staff can quickly look up or register walk-in customers.
    """
    name  = forms.CharField(
        max_length=200, label='Customer Name',
        widget=forms.TextInput(attrs={'class': _INPUT, 'placeholder': 'Full name'}),
    )
    phone = forms.CharField(
        max_length=20, label='Phone',
        widget=forms.TextInput(attrs={'class': _INPUT, 'placeholder': '09XXXXXXXXX'}),
    )
    email = forms.EmailField(
        required=False, label='Email (optional)',
        widget=forms.EmailInput(attrs={'class': _INPUT, 'placeholder': 'optional'}),
    )


class PaymentForm(forms.ModelForm):
    class Meta:
        model  = Payment
        fields = ['amount', 'method', 'kind']
        labels = {'amount': 'Amount (₱)'}
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': _INPUT, 'min': '0.01', 'step': '0.01',
            }),
            'method': forms.Select(attrs={'class': _INPUT}),
            'kind':   forms.Select(attrs={'class': _INPUT}),
        }
