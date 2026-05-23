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
