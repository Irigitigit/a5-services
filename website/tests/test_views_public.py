from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import User
from printing.models import Service, ServiceVariant
from rentals.models import TentType
from website.models import Inquiry, InquiryMessage


class LandingPageTest(TestCase):
    def test_public_access_no_login(self):
        response = self.client.get(reverse('website:landing'))
        self.assertEqual(response.status_code, 200)

    def test_uses_landing_template(self):
        response = self.client.get(reverse('website:landing'))
        self.assertTemplateUsed(response, 'website/landing.html')

    def test_staff_available_true_in_context(self):
        User.objects.create_user(
            username='avail_staff', password='x', role='staff', is_available=True
        )
        response = self.client.get(reverse('website:landing'))
        self.assertTrue(response.context['staff_available'])

    def test_staff_available_false_when_no_staff(self):
        response = self.client.get(reverse('website:landing'))
        self.assertFalse(response.context['staff_available'])

    def test_customer_is_available_does_not_set_staff_available(self):
        """A customer with is_available=True must not trigger the staff badge."""
        User.objects.create_user(
            username='cust_avail', password='x', role='customer', is_available=True
        )
        response = self.client.get(reverse('website:landing'))
        self.assertFalse(response.context['staff_available'])


class ServicesPageTest(TestCase):
    def test_public_access(self):
        response = self.client.get(reverse('website:services'))
        self.assertEqual(response.status_code, 200)

    def test_uses_services_template(self):
        response = self.client.get(reverse('website:services'))
        self.assertTemplateUsed(response, 'website/services.html')

    def test_context_has_printing_services_and_tent_types(self):
        svc = Service.objects.create(
            name='Paper Printing',
            category=Service.Category.PAPER_PRINTING,
            unit=Service.Unit.PER_PAGE,
        )
        ServiceVariant.objects.create(
            service=svc, label='A4 Color', unit_price='5.00'
        )
        TentType.objects.create(name='4x4 Tent', default_daily_rate='500.00', total_units=10, default_deposit='1000.00')
        response = self.client.get(reverse('website:services'))
        self.assertIn('printing_services', response.context)
        self.assertIn('tent_types', response.context)
        self.assertEqual(response.context['printing_services'].count(), 1)
        self.assertEqual(response.context['tent_types'].count(), 1)

    def test_inactive_services_excluded(self):
        Service.objects.create(
            name='Hidden',
            category=Service.Category.STICKER,
            unit=Service.Unit.PER_SHEET,
            is_active=False,
        )
        response = self.client.get(reverse('website:services'))
        self.assertEqual(response.context['printing_services'].count(), 0)


class ContactPageTest(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='cust1', password='pass', role='customer',
        )

    def test_anonymous_redirected_to_customer_login(self):
        """Unauthenticated visitors are redirected to the customer login, not staff login."""
        response = self.client.get(reverse('website:contact'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/signin/', response['Location'])
        self.assertNotIn('/accounts/login/', response['Location'])

    def test_customer_can_access(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse('website:contact'))
        self.assertEqual(response.status_code, 200)

    def test_uses_contact_template(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse('website:contact'))
        self.assertTemplateUsed(response, 'website/contact.html')

    def test_form_in_context(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse('website:contact'))
        self.assertIn('form', response.context)


class ContactThanksTest(TestCase):
    def test_public_access(self):
        response = self.client.get(reverse('website:contact_thanks'))
        self.assertEqual(response.status_code, 200)


@override_settings(RATELIMIT_ENABLE=False)
class InquirySubmitViewTest(TestCase):
    def setUp(self):
        self.url = reverse('website:inquiry_submit')
        self.valid_data = {
            'name': 'Test Visitor',
            'phone': '09171234567',
            'email': 'visitor@test.com',
            'service_interested': 'rental',
            'message': 'I need 3 tents for Saturday.',
        }

    def tearDown(self):
        cache.clear()

    def test_get_redirects_to_contact(self):
        response = self.client.get(self.url)
        # Contact page now requires login, so don't follow the chain — just
        # verify the immediate redirect target is /contact/.
        self.assertRedirects(response, reverse('website:contact'),
                             fetch_redirect_response=False)

    def test_valid_post_creates_inquiry(self):
        response = self.client.post(self.url, self.valid_data)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 1)
        inq = Inquiry.objects.first()
        self.assertEqual(inq.name, 'Test Visitor')
        self.assertEqual(inq.status, Inquiry.Status.NEW)

    def test_valid_post_creates_inquiry_message(self):
        self.client.post(self.url, self.valid_data)
        inq = Inquiry.objects.first()
        self.assertEqual(inq.messages.count(), 1)
        msg = inq.messages.first()
        self.assertEqual(msg.sender, InquiryMessage.Sender.CUSTOMER)
        self.assertIsNone(msg.author)
        self.assertEqual(msg.body, self.valid_data['message'])

    def test_honeypot_filled_discards_silently(self):
        data = dict(self.valid_data, website_url='http://spam.com')
        response = self.client.post(self.url, data)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 0)  # no inquiry created

    def test_invalid_form_rerenders_contact(self):
        bad_data = dict(self.valid_data, name='', phone='')
        response = self.client.post(self.url, bad_data)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/contact.html')

    def test_rate_limit_returns_429(self):
        # rate is 5/d — submit 5 invalid forms to exhaust the limit without
        # creating DB objects, then assert the 6th POST is blocked
        invalid = dict(self.valid_data, name='', phone='')
        cache.clear()
        with self.settings(RATELIMIT_ENABLE=True):
            for _ in range(5):  # reach the limit
                self.client.post(self.url, invalid)
            response = self.client.post(self.url, invalid)
            self.assertEqual(response.status_code, 429)


import time as time_module
from django.core.cache import cache as django_cache


class SecurityHardeningTest(TestCase):
    def setUp(self):
        django_cache.clear()

    def _post_contact(self, form_loaded_at):
        """POST to the contact form with given form_loaded_at timestamp."""
        return self.client.post(reverse('website:inquiry_submit'), {
            'name': 'Test Honeypot',
            'email': 'honeypot@example.com',
            'phone': '09170000099',
            'service_interested': 'rental',
            'message': 'This is a test message for the honeypot.',
            'website_url': '',  # honeypot blank
            'form_loaded_at': str(form_loaded_at),
        })

    def test_time_honeypot_fast_submit_discards(self):
        """Submissions in < 3s are silently discarded — no Inquiry created."""
        # Simulate form submitted immediately (now = loaded_at)
        now_ms = int(time_module.time() * 1000)
        response = self._post_contact(form_loaded_at=now_ms)
        # Should redirect to thanks (silent discard)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_time_honeypot_slow_submit_passes(self):
        """Submissions 5s after load are processed and create an Inquiry."""
        # Simulate form loaded 5 seconds ago
        five_sec_ago_ms = int((time_module.time() - 5) * 1000)
        response = self._post_contact(form_loaded_at=five_sec_ago_ms)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 1)


class CustomerSignupTest(TestCase):
    """Tests for email/password signup via allauth's /accounts/signup/."""

    def setUp(self):
        self.url = reverse('account_signup')
        self.valid_data = {
            'email': 'newcust@example.com',
            'password1': 'SecurePass123!',
            'password2': 'SecurePass123!',
        }

    def test_signup_sets_role_customer(self):
        """Email/password signup always produces a customer account."""
        self.client.post(self.url, self.valid_data)
        user = User.objects.get(email='newcust@example.com')
        self.assertEqual(user.role, 'customer')

    def test_signup_redirects_to_inquiry_mine(self):
        """After signup, user lands on the inquiry history page, not /dashboard/."""
        response = self.client.post(self.url, self.valid_data)
        self.assertRedirects(
            response, reverse('website:inquiry_mine'),
            fetch_redirect_response=False,
        )

    def test_adapter_get_login_redirect_customer(self):
        """Adapter returns /inquiries/mine/ for customer role."""
        from website.adapters import CustomerAccountAdapter
        from unittest.mock import MagicMock
        adapter = CustomerAccountAdapter()
        request = MagicMock()
        request.user.role = 'customer'
        url = adapter.get_login_redirect_url(request)
        self.assertEqual(url, reverse('website:inquiry_mine'))

    def test_adapter_get_login_redirect_staff(self):
        """Adapter returns /dashboard/ for staff role."""
        from website.adapters import CustomerAccountAdapter
        from unittest.mock import MagicMock
        adapter = CustomerAccountAdapter()
        request = MagicMock()
        request.user.role = 'staff'
        url = adapter.get_login_redirect_url(request)
        self.assertEqual(url, reverse('core:dashboard'))

    def test_adapter_get_login_redirect_admin(self):
        """Adapter returns /dashboard/ for admin role."""
        from website.adapters import CustomerAccountAdapter
        from unittest.mock import MagicMock
        adapter = CustomerAccountAdapter()
        request = MagicMock()
        request.user.role = 'admin'
        url = adapter.get_login_redirect_url(request)
        self.assertEqual(url, reverse('core:dashboard'))


class CustomerLoginViewTest(TestCase):
    """Tests for the customer-facing login page at /signin/."""

    def setUp(self):
        self.url = reverse('website:customer_login')
        self.customer = User.objects.create_user(
            username='cust_login',
            email='cust@test.com',
            password='TestPass123!',
            role='customer',
        )
        self.staff = User.objects.create_user(
            username='staff_login',
            password='TestPass123!',
            role='staff',
        )

    def test_get_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_uses_customer_login_template(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'website/customer_login.html')

    def test_authenticated_customer_redirected_to_mine(self):
        self.client.force_login(self.customer)
        response = self.client.get(self.url)
        self.assertRedirects(
            response, reverse('website:inquiry_mine'),
            fetch_redirect_response=False,
        )

    def test_authenticated_staff_redirected_to_dashboard(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertRedirects(
            response, reverse('core:dashboard'),
            fetch_redirect_response=False,
        )

    def test_valid_login_redirects_customer_to_inquiry_mine(self):
        """Posting valid credentials to /signin/ sends customers to /inquiries/mine/."""
        response = self.client.post(self.url, {
            'login': 'cust_login',   # allauth's form field is 'login', not 'username'
            'password': 'TestPass123!',
        })
        self.assertRedirects(
            response, reverse('website:inquiry_mine'),
            fetch_redirect_response=False,
        )

    def test_anonymous_visiting_inquiry_mine_redirected_to_customer_login(self):
        """Unauthenticated access to /inquiries/mine/ goes to /signin/, not /accounts/login/."""
        response = self.client.get(reverse('website:inquiry_mine'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/signin/', response['Location'])
        self.assertNotIn('/accounts/login/', response['Location'])


class LogoutBehaviourTest(TestCase):
    def test_logout_redirects_to_landing(self):
        """Authenticated user GET /accounts/logout/ → redirects to / (landing page)."""
        user = User.objects.create_user(username='logout_user', password='pass', role='customer')
        self.client.login(username='logout_user', password='pass')
        response = self.client.get(reverse('account_logout'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/')

    def test_user_is_logged_out_after_redirect(self):
        """After the logout redirect, the user's session is cleared."""
        user = User.objects.create_user(username='logout_user2', password='pass', role='customer')
        self.client.login(username='logout_user2', password='pass')
        response = self.client.get(reverse('account_logout'))
        self.assertEqual(response.status_code, 302)
        # Follow the redirect and verify the user is no longer authenticated
        self.assertFalse(response.wsgi_request.user.is_authenticated)


class AllauthBrandingTest(TestCase):
    def test_allauth_login_uses_website_base(self):
        """allauth's /accounts/login/ renders inside website/base.html via layout override."""
        response = self.client.get('/accounts/login/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/base.html')
        # Our branded layout is in use — the customer navbar brand is visible
        self.assertContains(response, 'A5')
        self.assertContains(response, 'tailwindcss.com')

    def test_allauth_login_uses_our_layout_override(self):
        """Our allauth/layouts/base.html override is active, not allauth's bundled version."""
        response = self.client.get('/accounts/login/')
        self.assertTemplateUsed(response, 'allauth/layouts/base.html')
        # The centering wrapper from our entrance.html override is present
        self.assertContains(response, 'max-w-md')

    def test_allauth_login_uses_our_entrance_override(self):
        """Our allauth/layouts/entrance.html override applies the centering container."""
        response = self.client.get('/accounts/login/')
        self.assertTemplateUsed(response, 'allauth/layouts/entrance.html')
        self.assertContains(response, 'max-w-md mx-auto px-4 py-16')
