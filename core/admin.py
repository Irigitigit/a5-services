from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Customer, Transaction, Payment, Receipt, ActivityLog


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Role & Availability', {'fields': ('role', 'is_available')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role & Availability', {'fields': ('role', 'is_available')}),
    )
    list_display = ('username', 'email', 'role', 'is_available', 'is_staff')
    list_filter  = ('role', 'is_available')


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display  = ('name', 'phone', 'email', 'account', 'created_at')
    search_fields = ('name', 'phone', 'email')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display    = ('__str__', 'customer', 'staff', 'business', 'total', 'status', 'created_at')
    list_filter     = ('business', 'status')
    search_fields   = ('customer__name',)
    readonly_fields = ('created_at', 'updated_at')

    def get_readonly_fields(self, request, obj=None):
        ro = list(self.readonly_fields)
        if not (request.user.is_superuser or getattr(request.user, 'role', '') == 'admin'):
            ro.append('status')
        return ro


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display  = ('__str__', 'transaction', 'method', 'kind', 'paid_at')
    list_filter   = ('method', 'kind')
    readonly_fields = ('paid_at', 'created_at', 'updated_at')


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display    = ('receipt_number', 'transaction', 'issued_at', 'emailed')
    readonly_fields = ('receipt_number', 'issued_at', 'created_at', 'updated_at')
    list_filter     = ('emailed',)
    actions         = ['send_receipt_email_action']

    @admin.action(description='Send receipt PDF by email')
    def send_receipt_email_action(self, request, queryset):
        from .services import send_receipt_email
        sent = 0
        for receipt in queryset:
            try:
                send_receipt_email(receipt)
                receipt.emailed = True
                receipt.save(update_fields=['emailed'])
                sent += 1
            except Exception as e:
                self.message_user(request, f"Failed to send {receipt.receipt_number}: {e}", level='error')
        if sent:
            self.message_user(request, f"Sent {sent} receipt(s) successfully.")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display    = ('timestamp', 'user', 'action', 'target_type', 'target_id')
    list_filter     = ('action',)
    readonly_fields = ('user', 'action', 'target_type', 'target_id', 'detail', 'timestamp')

    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
