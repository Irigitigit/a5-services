from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Send reminder emails for unhandled new inquiries. Full logic implemented in Phase 5.'

    def handle(self, *args, **options):
        # Phase 5 will implement:
        # - Find Inquiry objects with status='new'
        # - Check if any staff has is_available=True
        # - If no staff available, send reminder to all staff/admin
        # - Respect INQUIRY_REMINDER_INTERVAL_MINUTES setting
        # - Update Inquiry.last_reminder_at
        self.stdout.write(
            self.style.WARNING('send_inquiry_reminders: no-op stub — full logic added in Phase 5')
        )
