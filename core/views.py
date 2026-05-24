import csv
from datetime import date, timedelta
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core import reports

try:
    import weasyprint
except (ImportError, OSError):
    weasyprint = None


def admin_required(view_func):
    """Decorator: user must be authenticated AND have role='admin'.

    Unauthenticated users → redirect to login.
    Authenticated non-admin staff → 403 PermissionDenied.
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.role != 'admin':
            raise PermissionDenied('Admin access required.')
        return view_func(request, *args, **kwargs)
    return _wrapped


class RoleAwareLoginView(LoginView):
    """Redirect already-authenticated users away from the login page.

    After login, customers go to /inquiries/mine/, staff/admin go to /dashboard/.
    """

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self._role_redirect(request.user))
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return self._role_redirect(self.request.user)

    @staticmethod
    def _role_redirect(user):
        from django.urls import reverse
        if getattr(user, 'role', '') == 'customer':
            return reverse('website:inquiry_mine')
        return reverse('core:dashboard')


def staff_or_admin_required(view_func):
    """Allow access to staff and admin roles. Unauthenticated → login. Customer → 403."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.conf import settings as django_settings
            return redirect(f"{django_settings.LOGIN_URL}?next={request.path}")
        if getattr(request.user, 'role', '') not in ('staff', 'admin'):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return wrapper


def _parse_date_range(request, default_days=30):
    """Parse date_from / date_to from GET params.

    Defaults to the last `default_days` days ending today.
    Invalid / missing values fall back to the defaults silently.
    If date_from > date_to, the two are swapped automatically.
    """
    today = timezone.now().date()
    try:
        date_to = date.fromisoformat(request.GET.get('date_to', ''))
    except ValueError:
        date_to = today
    try:
        date_from = date.fromisoformat(request.GET.get('date_from', ''))
    except ValueError:
        date_from = date_to - timedelta(days=default_days - 1)
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    return date_from, date_to


@login_required
def dashboard(request):
    today = timezone.now().date()
    stats = reports.get_dashboard_stats(today)
    return render(request, 'core/dashboard.html', {'stats': stats})


@admin_required
def report_sales(request):
    date_from, date_to = _parse_date_range(request)
    data = reports.get_sales_report(date_from, date_to)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sales_report.csv"'
        w = csv.writer(response)
        w.writerow(['Date', 'ID', 'Business', 'Customer', 'Staff', 'Total', 'Status'])
        for txn in data['transactions']:
            w.writerow([
                txn.created_at.date(),
                txn.pk,
                txn.get_business_display(),
                txn.customer.name if txn.customer else '',
                txn.staff.username if txn.staff else '',
                txn.total,
                txn.get_status_display(),
            ])
        return response
    return render(request, 'core/reports/sales.html', {
        'data': data, 'date_from': date_from, 'date_to': date_to,
    })


@admin_required
def report_products(request):
    date_from, date_to = _parse_date_range(request)
    data = reports.get_product_breakdown(date_from, date_to)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="product_breakdown.csv"'
        w = csv.writer(response)
        w.writerow(['Type', 'Product', 'Units', 'Revenue'])
        for row in data['top_print_variants']:
            w.writerow(['Printing', row['variant__label'], row['units'], row['revenue']])
        for row in data['top_tent_types']:
            w.writerow(['Rental', row['tent_type__name'], row['units'], row['revenue']])
        return response
    return render(request, 'core/reports/products.html', {
        'data': data, 'date_from': date_from, 'date_to': date_to,
    })


@admin_required
def report_staff(request):
    date_from, date_to = _parse_date_range(request)
    rows = reports.get_staff_sales(date_from, date_to)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="staff_sales.csv"'
        w = csv.writer(response)
        w.writerow(['Username', 'First Name', 'Last Name', 'Transactions', 'Total'])
        for row in rows:
            w.writerow([
                row['staff__username'] or '(no staff)',
                row['staff__first_name'] or '',
                row['staff__last_name'] or '',
                row['count'],
                row['total'],
            ])
        return response
    return render(request, 'core/reports/staff.html', {
        'rows': rows, 'date_from': date_from, 'date_to': date_to,
    })


@admin_required
def report_balances(request):
    data = reports.get_outstanding_balances()
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="outstanding_balances.csv"'
        w = csv.writer(response)
        w.writerow(['Date', 'ID', 'Business', 'Customer', 'Total', 'Paid', 'Balance Due'])
        for txn in data['transactions']:
            w.writerow([
                txn.created_at.date(),
                txn.pk,
                txn.get_business_display(),
                txn.customer.name if txn.customer else '',
                txn.total,
                txn.amount_paid,
                txn.balance_due,
            ])
        return response
    return render(request, 'core/reports/balances.html', {'data': data})


@admin_required
def report_tents(request):
    data = reports.get_tents_status()
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="tents_status.csv"'
        w = csv.writer(response)
        w.writerow(['Order ID', 'Customer', 'Date Out', 'Date Due', 'Status'])
        for order in data['orders']:
            w.writerow([
                order.pk,
                order.customer.name,
                order.date_out,
                order.date_due,
                order.get_status_display(),
            ])
        return response
    return render(request, 'core/reports/tents.html', {'data': data})


@admin_required
def report_inquiries(request):
    date_from, date_to = _parse_date_range(request)
    data = reports.get_inquiry_funnel(date_from, date_to)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="inquiry_funnel.csv"'
        w = csv.writer(response)
        w.writerow(['Status', 'Count'])
        for status, count in data['counts'].items():
            w.writerow([status, count])
        w.writerow(['Total', data['total']])
        w.writerow(['Conversion Rate (%)', data['conversion_rate']])
        return response
    return render(request, 'core/reports/inquiries.html', {
        'data': data,
        'date_from': date_from,
        'date_to': date_to,
    })


@staff_or_admin_required
def receipt_pdf(request, receipt_number):
    """Serve a receipt as inline PDF, or as a download with ?download=1."""
    from .models import Receipt
    from .services import generate_receipt_pdf

    receipt = get_object_or_404(Receipt, receipt_number=receipt_number)
    pdf_bytes = generate_receipt_pdf(receipt)

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    if request.GET.get('download'):
        response['Content-Disposition'] = f'attachment; filename="receipt-{receipt_number}.pdf"'
    else:
        response['Content-Disposition'] = f'inline; filename="receipt-{receipt_number}.pdf"'
    return response
