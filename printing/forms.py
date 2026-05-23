from django import forms
from django.forms import inlineformset_factory

from .models import PricingTier, Service, ServiceVariant


class ServiceForm(forms.ModelForm):
    class Meta:
        model  = Service
        fields = ['name', 'category', 'unit', 'is_active']


class ServiceVariantForm(forms.ModelForm):
    class Meta:
        model  = ServiceVariant
        fields = ['label', 'size', 'color_mode', 'sided', 'unit_price', 'is_active']
        labels = {
            'unit_price': 'Unit Price (₱)',
            'color_mode': 'Color Mode',
        }


class PricingTierForm(forms.ModelForm):
    class Meta:
        model  = PricingTier
        fields = ['min_qty', 'unit_price']
        labels = {
            'min_qty':    'Min Quantity',
            'unit_price': 'Price (₱)',
        }


PricingTierFormSet = inlineformset_factory(
    ServiceVariant,
    PricingTier,
    form=PricingTierForm,
    extra=1,
    can_delete=True,
)


# ── Print Job POS forms ────────────────────────────────────────────────────────

from core.forms import CustomerLookupForm, PaymentForm  # noqa: F401 — re-exported
from .models import PrintJob, PrintJobItem

_INPUT = (
    'w-full border border-slate-200 dark:border-slate-600 rounded-lg px-4 py-2.5 text-sm '
    'bg-white dark:bg-slate-700 text-slate-900 dark:text-white '
    'focus:outline-none focus:ring-2 focus:ring-primary-400 transition'
)


class PrintJobForm(forms.ModelForm):
    class Meta:
        model   = PrintJob
        fields  = ['notes']
        widgets = {
            'notes': forms.Textarea(attrs={
                'rows': 2,
                'class': _INPUT,
                'placeholder': 'Rush order, special instructions…',
            }),
        }


class PrintJobItemForm(forms.ModelForm):
    class Meta:
        model  = PrintJobItem
        fields = ['variant', 'quantity', 'unit_price']
        labels = {'unit_price': 'Unit Price (₱)'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['variant'].queryset = (
            ServiceVariant.objects.filter(is_active=True).select_related('service')
        )
        self.fields['variant'].label_from_instance = (
            lambda obj: f"{obj.service.name} — {obj.label}"
        )


PrintJobItemFormSet = inlineformset_factory(
    PrintJob,
    PrintJobItem,
    form=PrintJobItemForm,
    extra=5,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
