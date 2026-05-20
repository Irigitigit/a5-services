from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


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
