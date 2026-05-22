from django.conf import settings
from django.db import models

from core.models import Customer


class Inquiry(models.Model):
    class ServiceInterested(models.TextChoices):
        RENTAL   = 'rental',   'Tent Rental'
        PRINTING = 'printing', 'Printing'
        GENERAL  = 'general',  'General'

    class Status(models.TextChoices):
        NEW       = 'new',       'New'
        CONTACTED = 'contacted', 'Contacted'
        CONVERTED = 'converted', 'Converted'
        CLOSED    = 'closed',    'Closed'

    customer           = models.ForeignKey(
        Customer, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='inquiries'
    )
    name               = models.CharField(max_length=200)
    phone              = models.CharField(max_length=20)
    email              = models.EmailField(blank=True)
    service_interested = models.CharField(
        max_length=10, choices=ServiceInterested.choices
    )
    message            = models.TextField()
    status             = models.CharField(
        max_length=10, choices=Status.choices, default=Status.NEW
    )
    handled_by         = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='handled_inquiries'
    )
    handled_at         = models.DateTimeField(null=True, blank=True)
    last_reminder_at   = models.DateTimeField(null=True, blank=True)
    created_at         = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Inquiry #{self.pk} — {self.name} ({self.get_status_display()})"


class InquiryMessage(models.Model):
    class Sender(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        STAFF    = 'staff',    'Staff'

    inquiry = models.ForeignKey(
        Inquiry, on_delete=models.CASCADE, related_name='messages'
    )
    sender  = models.CharField(max_length=10, choices=Sender.choices)
    author  = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='inquiry_messages'
    )
    body       = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_sender_display()} — {self.body[:40]}"
