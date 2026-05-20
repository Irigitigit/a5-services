from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Customer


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
