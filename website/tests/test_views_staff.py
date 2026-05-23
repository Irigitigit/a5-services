from django.test import TestCase
from django.urls import reverse

from core.models import Customer, User
from website.models import Inquiry, InquiryMessage


def _make_staff(**kw):
    defaults = dict(username='staff_user', password='pass', role='staff')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_admin(**kw):
    defaults = dict(username='admin_user', password='pass', role='admin')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_customer(**kw):
    defaults = dict(username='cust_user', password='pass', role='customer')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_inquiry(**kw):
    defaults = dict(
        name='Test', phone='0917',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='Need tents.',
    )
    defaults.update(kw)
    return Inquiry.objects.create(**defaults)


class InquiryListViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.customer = _make_customer()
        self.url = reverse('website:inquiry_list')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_customer_gets_403(self):
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_staff_can_view(self):
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_list.html')

    def test_status_filter(self):
        _make_inquiry(status=Inquiry.Status.NEW)
        _make_inquiry(status=Inquiry.Status.CLOSED)
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url + '?status=closed')
        self.assertEqual(response.context['inquiries'].count(), 1)

    def test_default_shows_new_and_contacted(self):
        _make_inquiry(status=Inquiry.Status.NEW)
        _make_inquiry(status=Inquiry.Status.CONTACTED)
        _make_inquiry(status=Inquiry.Status.CLOSED)
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.context['inquiries'].count(), 2)


class InquiryDetailViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.customer = _make_customer()
        self.inquiry = _make_inquiry()
        self.url = reverse('website:inquiry_detail', args=[self.inquiry.pk])

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_customer_gets_403(self):
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_staff_can_view_detail(self):
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_detail.html')


class InquiryReplyViewTest(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.staff = _make_staff()
        self.inquiry = _make_inquiry()
        self.url = reverse('website:inquiry_reply', args=[self.inquiry.pk])

    def test_staff_reply_creates_message(self):
        self.client.login(username='staff_user', password='pass')
        self.client.post(self.url, {'body': 'We can help.'})
        self.assertEqual(self.inquiry.messages.count(), 1)
        msg = self.inquiry.messages.first()
        self.assertEqual(msg.sender, InquiryMessage.Sender.STAFF)
        self.assertEqual(msg.author, self.staff)

    def test_reply_advances_status_from_new_to_contacted(self):
        self.client.login(username='staff_user', password='pass')
        self.client.post(self.url, {'body': 'Hello!'})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONTACTED)
        self.assertEqual(self.inquiry.handled_by, self.staff)
        self.assertIsNotNone(self.inquiry.handled_at)

    def test_reply_does_not_re_advance_if_already_contacted(self):
        self.inquiry.status = Inquiry.Status.CONTACTED
        self.inquiry.save()
        self.client.login(username='staff_user', password='pass')
        self.client.post(self.url, {'body': 'Follow up.'})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONTACTED)


class InquiryStatusViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.inquiry = _make_inquiry()

    def test_status_update(self):
        self.client.login(username='staff_user', password='pass')
        url = reverse('website:inquiry_status', args=[self.inquiry.pk])
        self.client.post(url, {'new_status': 'closed'})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CLOSED)


class InquiryConvertViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.inquiry = _make_inquiry(name='Pedro Reyes', phone='09181234567')

    def test_convert_creates_customer_if_not_exists(self):
        self.client.login(username='staff_user', password='pass')
        url = reverse('website:inquiry_convert', args=[self.inquiry.pk])
        self.client.post(url)
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONVERTED)
        self.assertIsNotNone(self.inquiry.customer)
        customer = Customer.objects.get(phone='09181234567')
        self.assertEqual(customer.name, 'Pedro Reyes')

    def test_convert_links_existing_customer(self):
        existing = Customer.objects.create(name='Pedro Reyes', phone='09181234567')
        self.client.login(username='staff_user', password='pass')
        url = reverse('website:inquiry_convert', args=[self.inquiry.pk])
        self.client.post(url)
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONVERTED)
        self.assertEqual(self.inquiry.customer, existing)
        self.assertEqual(Customer.objects.filter(phone='09181234567').count(), 1)
