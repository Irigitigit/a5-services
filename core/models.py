from decimal import Decimal

from django.conf import settings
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


class Customer(TimeStampedModel):
    name    = models.CharField(max_length=200)
    phone   = models.CharField(max_length=20)
    email   = models.EmailField(blank=True)
    notes   = models.TextField(blank=True)
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='customer_profile',
    )

    def __str__(self):
        return self.name


class Transaction(TimeStampedModel):
    class Business(models.TextChoices):
        RENTAL   = 'rental',   'Rental'
        PRINTING = 'printing', 'Printing'

    class Status(models.TextChoices):
        OPEN           = 'open',          'Open'
        PAID           = 'paid',          'Paid'
        PARTIALLY_PAID = 'partially_paid', 'Partially Paid'
        VOID           = 'void',          'Void'

    customer   = models.ForeignKey(
        Customer, on_delete=models.PROTECT,
        null=True, blank=True, related_name='transactions'
    )
    staff      = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name='transactions'
    )
    business   = models.CharField(max_length=10, choices=Business.choices)
    subtotal   = models.DecimalField(max_digits=10, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    total      = models.DecimalField(max_digits=10, decimal_places=2)
    status     = models.CharField(
        max_length=15, choices=Status.choices, default=Status.OPEN
    )

    def clean(self):
        """Enforce that total == subtotal + tax_amount."""
        from django.core.exceptions import ValidationError
        if self.subtotal is not None and self.tax_amount is not None and self.total is not None:
            expected = self.subtotal + self.tax_amount
            if self.total != expected:
                raise ValidationError(
                    f'total ({self.total}) must equal subtotal + tax_amount '
                    f'({self.subtotal} + {self.tax_amount} = {expected})'
                )

    def delete(self, *args, **kwargs):
        """
        Hard deletes of transactions are forbidden.
        Use status=VOID + an ActivityLog entry instead.
        """
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied(
            f"Transaction {self.pk} cannot be hard-deleted. "
            "Set status to VOID and log an ActivityLog entry instead."
        )

    def __str__(self):
        return f"TXN-{self.pk} ({self.get_business_display()})"


class Payment(TimeStampedModel):
    class Method(models.TextChoices):
        CASH  = 'cash',  'Cash'
        GCASH = 'gcash', 'GCash'

    class Kind(models.TextChoices):
        PAYMENT     = 'payment',     'Payment'
        DEPOSIT     = 'deposit',     'Deposit'
        DOWNPAYMENT = 'downpayment', 'Downpayment'
        REFUND      = 'refund',      'Refund'

    transaction = models.ForeignKey(
        Transaction, on_delete=models.PROTECT, related_name='payments'
    )
    amount  = models.DecimalField(max_digits=10, decimal_places=2)
    method  = models.CharField(max_length=20, choices=Method.choices, default=Method.CASH)
    kind    = models.CharField(max_length=15, choices=Kind.choices, default=Kind.PAYMENT)
    paid_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_kind_display()} ₱{self.amount}"


class Receipt(TimeStampedModel):
    transaction    = models.OneToOneField(
        Transaction, on_delete=models.PROTECT, related_name='receipt'
    )
    receipt_number = models.CharField(max_length=20, unique=True)
    pdf_file       = models.FileField(upload_to='receipts/%Y/%m/', blank=True)
    issued_at      = models.DateTimeField(auto_now_add=True)
    emailed        = models.BooleanField(default=False)

    def __str__(self):
        return self.receipt_number


class ActivityLog(models.Model):
    """Immutable audit log. Does not inherit TimeStampedModel — no updated_at by design.
    Log entries are never modified after creation.
    """
    user        = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='activity_logs'
    )
    action      = models.CharField(max_length=100)
    target_type = models.CharField(max_length=50, blank=True)
    target_id   = models.PositiveIntegerField(null=True, blank=True)
    detail      = models.TextField(blank=True)
    timestamp   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp', '-pk']

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M} | {self.action}"
