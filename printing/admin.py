from django.contrib import admin
from .models import Service, ServiceVariant, PricingTier, PrintJob, PrintJobItem, PrintFile


class PricingTierInline(admin.TabularInline):
    model  = PricingTier
    extra  = 1
    fields = ('min_qty', 'unit_price')


class ServiceVariantInline(admin.TabularInline):
    model           = ServiceVariant
    extra           = 1
    readonly_fields = ('created_at', 'updated_at')
    fields          = ('label', 'size', 'color_mode', 'sided', 'unit_price', 'is_active')


class PrintJobItemInline(admin.TabularInline):
    model           = PrintJobItem
    extra           = 1
    readonly_fields = ('line_total', 'created_at', 'updated_at')
    fields          = ('variant', 'quantity', 'unit_price', 'line_total')


class PrintFileInline(admin.TabularInline):
    model           = PrintFile
    extra           = 0
    readonly_fields = ('original_name', 'uploaded_at')
    fields          = ('file', 'original_name', 'uploaded_at')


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

    def get_readonly_fields(self, request, obj=None):
        ro = list(self.readonly_fields)
        if not request.user.is_superuser:
            ro.append('unit_price')
        return ro


@admin.register(PrintJob)
class PrintJobAdmin(admin.ModelAdmin):
    list_display    = ('__str__', 'customer', 'transaction', 'status', 'created_at')
    list_filter     = ('status',)
    search_fields   = ('customer__name', 'notes')
    readonly_fields = ('transaction', 'created_at', 'updated_at')
    inlines         = [PrintJobItemInline, PrintFileInline]
