from django.contrib import admin
from .models import Service, ServiceVariant, PricingTier


class PricingTierInline(admin.TabularInline):
    model  = PricingTier
    extra  = 1
    fields = ('min_qty', 'unit_price')


class ServiceVariantInline(admin.TabularInline):
    model           = ServiceVariant
    extra           = 1
    readonly_fields = ('created_at', 'updated_at')
    fields          = ('label', 'size', 'color_mode', 'sided', 'unit_price', 'is_active')


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display    = ('name', 'category', 'unit', 'is_active', 'created_at')
    list_filter     = ('category', 'unit', 'is_active')
    search_fields   = ('name',)
    readonly_fields = ('created_at', 'updated_at')
    inlines         = [ServiceVariantInline]


@admin.register(ServiceVariant)
class ServiceVariantAdmin(admin.ModelAdmin):
    list_display    = ('label', 'service', 'unit_price', 'is_active', 'created_at')
    list_filter     = ('service', 'is_active', 'color_mode', 'sided')
    search_fields   = ('label', 'service__name')
    readonly_fields = ('created_at', 'updated_at')
    inlines         = [PricingTierInline]
