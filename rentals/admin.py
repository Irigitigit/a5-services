from django.contrib import admin
from .models import TentType, RentalOrder


@admin.register(TentType)
class TentTypeAdmin(admin.ModelAdmin):
    list_display    = ('name', 'total_units', 'default_daily_rate', 'default_deposit', 'created_at')
    search_fields   = ('name',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(RentalOrder)
class RentalOrderAdmin(admin.ModelAdmin):
    list_display    = ('__str__', 'customer', 'date_out', 'date_due', 'status', 'deposit_amount', 'created_at')
    list_filter     = ('status', 'date_out')
    search_fields   = ('customer__name',)
    readonly_fields = ('transaction', 'created_at', 'updated_at')
    # RentalLineItemInline added in Task 3
