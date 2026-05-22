from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from core.models import User


def _staff_recipients():
    """Return non-empty email addresses for all admin and staff users."""
    return list(
        User.objects.filter(role__in=['admin', 'staff'])
        .exclude(email='')
        .values_list('email', flat=True)
    )


def send_inquiry_notification(inquiry):
    """Email all staff/admin with a non-empty email when a new inquiry arrives."""
    recipients = _staff_recipients()
    if not recipients:
        return
    send_mail(
        subject=f"New inquiry from {inquiry.name} — {inquiry.get_service_interested_display()}",
        message=render_to_string(
            'website/email/inquiry_notification.txt', {'inquiry': inquiry}
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipients,
        fail_silently=True,
    )


def send_reminder_email(inquiry):
    """Email all staff/admin a reminder about an unanswered inquiry."""
    recipients = _staff_recipients()
    if not recipients:
        return
    send_mail(
        subject=f"Reminder: unanswered inquiry from {inquiry.name}",
        message=render_to_string(
            'website/email/inquiry_reminder.txt', {'inquiry': inquiry}
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipients,
        fail_silently=True,
    )
