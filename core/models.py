from django.contrib.auth.models import AbstractUser
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class User(AbstractUser):
    """
    Custom user model for the project.
    Does NOT inherit TimeStampedModel — AbstractUser already provides
    `date_joined` and `last_login`. Adding created_at/updated_at on top
    would be redundant and cause migration confusion.
    """
    class Role(models.TextChoices):
        ADMIN    = 'admin',    'Admin'
        STAFF    = 'staff',    'Staff'
        CUSTOMER = 'customer', 'Customer'

    role         = models.CharField(
        max_length=10, choices=Role.choices, default=Role.STAFF
    )
    is_available = models.BooleanField(
        default=False,
        help_text='Staff presence toggle. Only meaningful for admin/staff roles. '
                  'When True, inquiry reminder emails stop being sent.'
    )
