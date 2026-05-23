from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import User, Customer, Transaction, Receipt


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
        self.assertRedirects(response, '/accounts/login/?next=/dashboard/')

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


class SalesReportViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()
        self.url = reverse('core:report_sales')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/sales.html')

    def test_csv_export_returns_csv_content_type(self):
        self.client.login(username='admin_user', password='pass123')
        today = timezone.now().date().isoformat()
        response = self.client.get(f'{self.url}?export=csv&date_from={today}&date_to={today}')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])

    def test_csv_has_header_row(self):
        self.client.login(username='admin_user', password='pass123')
        today = timezone.now().date().isoformat()
        response = self.client.get(f'{self.url}?export=csv&date_from={today}&date_to={today}')
        content = response.content.decode('utf-8')
        self.assertIn('Date', content)
        self.assertIn('Total', content)


class ProductBreakdownViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()
        self.url = reverse('core:report_products')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/products.html')

    def test_csv_export_returns_csv_content_type(self):
        self.client.login(username='admin_user', password='pass123')
        today = timezone.now().date().isoformat()
        response = self.client.get(f'{self.url}?export=csv&date_from={today}&date_to={today}')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])


class StaffSalesViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()
        self.url = reverse('core:report_staff')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/staff.html')

    def test_csv_export_returns_csv_content_type(self):
        self.client.login(username='admin_user', password='pass123')
        today = timezone.now().date().isoformat()
        response = self.client.get(f'{self.url}?export=csv&date_from={today}&date_to={today}')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])


class BalancesViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()
        self.url = reverse('core:report_balances')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/balances.html')

    def test_csv_export_returns_csv_content_type(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(f'{self.url}?export=csv')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])


class TentsViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()
        self.url = reverse('core:report_tents')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/tents.html')

    def test_csv_export_returns_csv_content_type(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(f'{self.url}?export=csv')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])


class InquiryReportViewTest(TestCase):
    def setUp(self):
        from core.models import User
        self.admin = User.objects.create_user(username='admin_r', password='pass', role='admin')
        self.staff = User.objects.create_user(username='staff_r', password='pass', role='staff')
        self.url = reverse('core:report_inquiries')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_r', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_r', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/inquiries.html')

    def test_csv_export(self):
        self.client.login(username='admin_r', password='pass')
        response = self.client.get(self.url + '?export=csv')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
        self.assertIn('inquiry_funnel.csv', response['Content-Disposition'])


class ReceiptPDFViewTest(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='staff_rcpt', password='pass123', role='staff'
        )
        self.admin_user = User.objects.create_user(
            username='admin_rcpt', password='pass123', role='admin'
        )
        self.customer_user = User.objects.create_user(
            username='cust_rcpt', password='pass123', role='customer'
        )
        self.customer = Customer.objects.create(name='Test Receipt Customer', phone='09170000099')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )
        self.receipt = Receipt.objects.create(
            transaction=self.txn,
            receipt_number='R-TEST-777',
        )

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(reverse('core:receipt_pdf', args=['R-TEST-777']))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response['Location'])

    def test_customer_gets_403(self):
        self.client.login(username='cust_rcpt', password='pass123')
        response = self.client.get(reverse('core:receipt_pdf', args=['R-TEST-777']))
        self.assertEqual(response.status_code, 403)

    @patch('core.services.generate_receipt_pdf', return_value=b'%PDF-1.4 fake')
    def test_staff_can_view_pdf(self, mock_gen):
        self.client.login(username='staff_rcpt', password='pass123')
        response = self.client.get(reverse('core:receipt_pdf', args=['R-TEST-777']))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')

    @patch('core.services.generate_receipt_pdf', return_value=b'%PDF-1.4 fake')
    def test_download_param_sets_attachment_disposition(self, mock_gen):
        self.client.login(username='admin_rcpt', password='pass123')
        response = self.client.get(
            reverse('core:receipt_pdf', args=['R-TEST-777']) + '?download=1'
        )
        self.assertIn('attachment', response.get('Content-Disposition', ''))


class PermissionTighteningTest(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='staff_permtest', password='pass123', role='staff'
        )
        self.admin_user = User.objects.create_user(
            username='admin_permtest', password='pass123', role='admin'
        )

    def test_staff_cannot_access_sales_report(self):
        self.client.login(username='staff_permtest', password='pass123')
        response = self.client.get(reverse('core:report_sales'))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_sales_report(self):
        self.client.login(username='admin_permtest', password='pass123')
        response = self.client.get(reverse('core:report_sales'))
        self.assertEqual(response.status_code, 200)
