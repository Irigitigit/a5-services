from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import User
from printing.models import Service, ServiceVariant
from rentals.models import TentType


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
    def test_public_access(self):
        response = self.client.get(reverse('website:contact'))
        self.assertEqual(response.status_code, 200)

    def test_uses_contact_template(self):
        response = self.client.get(reverse('website:contact'))
        self.assertTemplateUsed(response, 'website/contact.html')

    def test_form_in_context(self):
        response = self.client.get(reverse('website:contact'))
        self.assertIn('form', response.context)


class ContactThanksTest(TestCase):
    def test_public_access(self):
        response = self.client.get(reverse('website:contact_thanks'))
        self.assertEqual(response.status_code, 200)
