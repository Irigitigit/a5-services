from django.contrib import admin

from .models import Inquiry, InquiryMessage


class InquiryMessageInline(admin.TabularInline):
    model           = InquiryMessage
    extra           = 0
    readonly_fields = ('sender', 'author', 'created_at')
    fields          = ('sender', 'author', 'body', 'created_at')


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display    = ('name', 'phone', 'service_interested', 'status', 'created_at')
    list_filter     = ('status', 'service_interested')
    search_fields   = ('name', 'phone', 'email')
    readonly_fields = ('created_at', 'handled_at', 'last_reminder_at')
    inlines         = [InquiryMessageInline]
