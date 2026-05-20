from django.contrib.auth.models import AbstractUser
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN    = 'admin',    'Admin'
        STAFF    = 'staff',    'Staff'
        CUSTOMER = 'customer', 'Customer'

    role         = models.CharField(
        max_length=10, choices=Role.choices, default=Role.STAFF
    )
    is_available = models.BooleanField(default=False)
