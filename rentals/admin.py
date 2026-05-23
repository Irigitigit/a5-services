from django.contrib import admin
from .models import TentType, RentalOrder, RentalLineItem, CustomTentSale


class RentalLineItemInline(admin.TabularInline):
    model           = RentalLineItem
    extra           = 1
    readonly_fields = ('line_total', 'created_at', 'updated_at')
    fields          = ('tent_type', 'quantity', 'daily_rate', 'days', 'line_total')


@admin.register(TentType)
class TentTypeAdmin(admin.ModelAdmin):
    list_display    = ('name', 'total_units', 'default_daily_rate', 'default_deposit', 'created_at')
    search_fields   = ('name',)
    readonly_fields = ('created_at', 'updated_at')

    def get_readonly_fields(self, request, obj=None):
        ro = list(self.readonly_fields)
        if not request.user.is_superuser:
            ro += ['default_daily_rate', 'default_deposit']
        return ro


@admin.register(RentalOrder)
class RentalOrderAdmin(admin.ModelAdmin):
    list_display    = ('__str__', 'customer', 'date_out', 'date_due', 'status', 'deposit_amount', 'created_at')
    list_filter     = ('status', 'date_out')
    search_fields   = ('customer__name',)
    readonly_fields = ('transaction', 'created_at', 'updated_at')
    inlines         = [RentalLineItemInline]


@admin.register(CustomTentSale)
class CustomTentSaleAdmin(admin.ModelAdmin):
    list_display    = ('__str__', 'customer', 'agreed_price', 'status', 'created_at')
    list_filter     = ('status',)
    search_fields   = ('customer__name',)
    readonly_fields = ('transaction', 'created_at', 'updated_at')
