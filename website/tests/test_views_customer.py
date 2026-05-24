from django.test import TestCase
from django.urls import reverse

from core.models import Customer, User
from website.models import Inquiry, InquiryMessage


def _make_customer_user(**kw):
    defaults = dict(username='cust_user', password='pass', role='customer')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_customer_record(user, **kw):
    defaults = dict(name='Customer Name', phone='09170000000')
    defaults.update(kw)
    return Customer.objects.create(account=user, **defaults)


def _make_inquiry(customer=None, **kw):
    defaults = dict(
        name='Customer Name',
        phone='09170000000',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='Need tents.',
    )
    defaults.update(kw)
    return Inquiry.objects.create(customer=customer, **defaults)


class InquiryMineViewTest(TestCase):
    def setUp(self):
        self.user = _make_customer_user()
        self.customer = _make_customer_record(self.user)
        self.url = reverse('website:inquiry_mine')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/signin/?next={self.url}')

    def test_staff_gets_403(self):
        staff = User.objects.create_user(username='staff', password='pass', role='staff')
        self.client.login(username='staff', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_customer_can_view(self):
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_mine.html')

    def test_only_own_inquiries_shown(self):
        # own inquiry
        _make_inquiry(customer=self.customer)
        # another customer's inquiry
        other_user = User.objects.create_user(username='other', password='x', role='customer')
        other_cust = Customer.objects.create(account=other_user, name='Other', phone='0918')
        _make_inquiry(customer=other_cust)

        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.context['inquiries'].count(), 1)


class InquiryMineDetailViewTest(TestCase):
    def setUp(self):
        self.user = _make_customer_user()
        self.customer = _make_customer_record(self.user)
        self.inquiry = _make_inquiry(customer=self.customer)
        self.url = reverse('website:inquiry_mine_detail', args=[self.inquiry.pk])

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/signin/?next={self.url}')

    def test_customer_can_view_own(self):
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_mine_detail.html')

    def test_customer_cannot_view_other_inquiry(self):
        other_user = User.objects.create_user(username='other', password='x', role='customer')
        other_cust = Customer.objects.create(account=other_user, name='Other', phone='0918')
        other_inquiry = _make_inquiry(customer=other_cust)
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(
            reverse('website:inquiry_mine_detail', args=[other_inquiry.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_replies_in_context(self):
        """Context key is 'replies' (not 'thread') and contains InquiryMessages."""
        InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            body='Hello staff',
        )
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertIn('replies', response.context)
        self.assertEqual(response.context['replies'].count(), 1)

    def test_can_reply_in_context(self):
        """Context always contains can_reply=True so the reply form is visible."""
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertTrue(response.context.get('can_reply'))
