from django.test import TestCase
from django.urls import reverse

from core.models import User


def _make_admin(**kwargs):
    defaults = dict(username='admin_user', password='pass123', role='admin')
    defaults.update(kwargs)
    return User.objects.create_user(**defaults)


def _make_staff(**kwargs):
    defaults = dict(username='staff_user', password='pass123', role='staff')
    defaults.update(kwargs)
    return User.objects.create_user(**defaults)


class DashboardViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(reverse('core:dashboard'))
        self.assertRedirects(response, '/accounts/login/?next=/')

    def test_staff_can_view_dashboard(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(reverse('core:dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_dashboard(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(reverse('core:dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_uses_correct_template(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(reverse('core:dashboard'))
        self.assertTemplateUsed(response, 'core/dashboard.html')

    def test_dashboard_context_has_stats(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(reverse('core:dashboard'))
        self.assertIn('stats', response.context)
        stats = response.context['stats']
        for key in ('today_total', 'rental_total', 'printing_total',
                    'pending_jobs', 'tents_out', 'recent_activity'):
            self.assertIn(key, stats, msg=f"stats missing key: {key}")
