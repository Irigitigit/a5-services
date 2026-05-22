from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import User
from website.models import Inquiry
from website.services import send_reminder_email


class Command(BaseCommand):
    help = 'Send reminder emails for unanswered new inquiries when no staff is available.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Log what would be sent without actually sending emails.',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        if User.objects.filter(is_available=True, role__in=['staff', 'admin']).exists():
            self.stdout.write('Staff available — no reminders needed.')
            return

        new_inquiries = Inquiry.objects.filter(status=Inquiry.Status.NEW)
        interval = timedelta(minutes=settings.INQUIRY_REMINDER_INTERVAL_MINUTES)
        now = timezone.now()
        count = 0

        for inquiry in new_inquiries:
            should_send = (
                inquiry.last_reminder_at is None
                or now - inquiry.last_reminder_at >= interval
            )
            if not should_send:
                continue
            if dry_run:
                self.stdout.write(f'Would send reminder for inquiry #{inquiry.pk}.')
                continue
            send_reminder_email(inquiry)
            Inquiry.objects.filter(pk=inquiry.pk).update(last_reminder_at=now)
            count += 1

        self.stdout.write(f'Sent {count} reminder(s).')
