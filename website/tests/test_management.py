from datetime import timedelta

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.models import User
from website.models import Inquiry


def _make_staff_email(**kw):
    defaults = dict(username='staff_m', password='x', role='staff', email='staff@biz.com')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_inquiry(**kw):
    defaults = dict(
        name='Test', phone='0917',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='Need help.',
        status=Inquiry.Status.NEW,
    )
    defaults.update(kw)
    return Inquiry.objects.create(**defaults)


class SendInquiryRemindersCommandTest(TestCase):
    def setUp(self):
        _make_staff_email()

    def test_no_send_when_staff_available(self):
        User.objects.filter(role='staff').update(is_available=True)
        _make_inquiry()
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 0)

    def test_sends_for_new_inquiry_with_no_staff_available(self):
        _make_inquiry()
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 1)

    def test_updates_last_reminder_at(self):
        inq = _make_inquiry()
        self.assertIsNone(inq.last_reminder_at)
        call_command('send_inquiry_reminders')
        inq.refresh_from_db()
        self.assertIsNotNone(inq.last_reminder_at)

    def test_respects_minimum_interval(self):
        recent = timezone.now() - timedelta(minutes=5)
        inq = _make_inquiry(last_reminder_at=recent)
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 0)  # too soon to send again

    def test_sends_when_interval_elapsed(self):
        old = timezone.now() - timedelta(hours=2)
        _make_inquiry(last_reminder_at=old)
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 1)

    def test_does_not_send_for_contacted_inquiry(self):
        _make_inquiry(status=Inquiry.Status.CONTACTED)
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 0)

    def test_dry_run_does_not_send(self):
        _make_inquiry()
        call_command('send_inquiry_reminders', '--dry-run')
        self.assertEqual(len(mail.outbox), 0)

    def test_dry_run_does_not_update_last_reminder_at(self):
        inq = _make_inquiry()
        call_command('send_inquiry_reminders', '--dry-run')
        inq.refresh_from_db()
        self.assertIsNone(inq.last_reminder_at)
