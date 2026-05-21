from django.contrib import admin
from .models import TentType


@admin.register(TentType)
class TentTypeAdmin(admin.ModelAdmin):
    list_display    = ('name', 'total_units', 'default_daily_rate', 'default_deposit', 'created_at')
    search_fields   = ('name',)
    readonly_fields = ('created_at', 'updated_at')
