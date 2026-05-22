from django.test import TestCase
from django.utils import timezone

from core.models import Customer, User
from website.models import Inquiry, InquiryMessage


class InquiryModelTest(TestCase):
    def test_create_inquiry_minimal(self):
        inq = Inquiry.objects.create(
            name='Juan dela Cruz',
            phone='09171234567',
            service_interested=Inquiry.ServiceInterested.RENTAL,
            message='I need 5 tents for a wedding.',
        )
        self.assertEqual(inq.status, Inquiry.Status.NEW)
        self.assertEqual(inq.email, '')
        self.assertIsNone(inq.customer)
        self.assertIsNone(inq.handled_by)
        self.assertIsNone(inq.handled_at)
        self.assertIsNone(inq.last_reminder_at)
        self.assertIsNotNone(inq.created_at)

    def test_str_includes_name(self):
        inq = Inquiry.objects.create(
            name='Maria Santos',
            phone='09179999999',
            service_interested=Inquiry.ServiceInterested.PRINTING,
            message='I need flyers.',
        )
        self.assertIn('Maria Santos', str(inq))

    def test_all_status_choices(self):
        choices = [c.value for c in Inquiry.Status]
        for expected in ('new', 'contacted', 'converted', 'closed'):
            self.assertIn(expected, choices)

    def test_all_service_interested_choices(self):
        choices = [c.value for c in Inquiry.ServiceInterested]
        for expected in ('rental', 'printing', 'general'):
            self.assertIn(expected, choices)

    def test_no_updated_at(self):
        inq = Inquiry.objects.create(
            name='Test',
            phone='0',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Hello',
        )
        self.assertFalse(hasattr(inq, 'updated_at'))

    def test_linked_to_customer(self):
        customer = Customer.objects.create(name='Linked', phone='0917')
        inq = Inquiry.objects.create(
            name='Linked',
            phone='0917',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Test',
            customer=customer,
        )
        self.assertEqual(inq.customer, customer)


class InquiryMessageModelTest(TestCase):
    def setUp(self):
        self.inquiry = Inquiry.objects.create(
            name='Test',
            phone='0',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Hello',
        )

    def test_create_customer_message(self):
        msg = InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            body='Hello, I need tents.',
        )
        self.assertIsNone(msg.author)
        self.assertIsNotNone(msg.created_at)
        self.assertFalse(hasattr(msg, 'updated_at'))

    def test_create_staff_message(self):
        staff = User.objects.create_user(
            username='staff1', password='pass', role='staff'
        )
        msg = InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.STAFF,
            author=staff,
            body='We can help you.',
        )
        self.assertEqual(msg.author, staff)

    def test_str_is_sender_and_snippet(self):
        msg = InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            body='Test message body',
        )
        self.assertIn('Customer', str(msg))
