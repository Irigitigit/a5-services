from django.contrib import admin
from .models import Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display    = ('name', 'category', 'unit', 'is_active', 'created_at')
    list_filter     = ('category', 'unit', 'is_active')
    search_fields   = ('name',)
    readonly_fields = ('created_at', 'updated_at')
    # ServiceVariantInline added in Task 2
