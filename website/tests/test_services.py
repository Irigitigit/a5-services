from django.core import mail
from django.test import TestCase

from core.models import User
from website.models import Inquiry
from website.services import send_inquiry_notification, send_reminder_email


def _make_inquiry(**kwargs):
    defaults = dict(
        name='Test Customer',
        phone='09171234567',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='I need tents.',
    )
    defaults.update(kwargs)
    return Inquiry.objects.create(**defaults)


class SendInquiryNotificationTest(TestCase):
    def setUp(self):
        User.objects.create_user(
            username='admin1', password='x', role='admin', email='admin@biz.com'
        )
        User.objects.create_user(
            username='staff1', password='x', role='staff', email='staff@biz.com'
        )
        # customer — should NOT receive notification
        User.objects.create_user(
            username='cust1', password='x', role='customer', email='cust@test.com'
        )

    def test_sends_to_admin_and_staff(self):
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('admin@biz.com', mail.outbox[0].recipients())
        self.assertIn('staff@biz.com', mail.outbox[0].recipients())

    def test_excludes_customer_email(self):
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        self.assertNotIn('cust@test.com', mail.outbox[0].recipients())

    def test_skips_empty_email_addresses(self):
        User.objects.create_user(
            username='noemail', password='x', role='staff', email=''
        )
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        # should still send — just not to the empty-email staff member
        self.assertEqual(len(mail.outbox), 1)

    def test_no_send_when_no_recipients(self):
        User.objects.filter(role__in=['admin', 'staff']).update(email='')
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        self.assertEqual(len(mail.outbox), 0)

    def test_subject_contains_inquiry_name(self):
        inq = _make_inquiry(name='Maria Santos')
        send_inquiry_notification(inq)
        self.assertIn('Maria Santos', mail.outbox[0].subject)


class SendReminderEmailTest(TestCase):
    def setUp(self):
        User.objects.create_user(
            username='staff2', password='x', role='staff', email='staff2@biz.com'
        )

    def test_sends_reminder(self):
        inq = _make_inquiry()
        send_reminder_email(inq)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('staff2@biz.com', mail.outbox[0].recipients())

    def test_subject_contains_reminder(self):
        inq = _make_inquiry(name='Pedro Cruz')
        send_reminder_email(inq)
        self.assertIn('Reminder', mail.outbox[0].subject)
        self.assertIn('Pedro Cruz', mail.outbox[0].subject)
