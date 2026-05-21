# Phase 4 — Dashboard & Reporting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a staff-facing dashboard (today's sales, pending jobs, tents out, recent activity) and five admin-only reports (sales by date range, product breakdown, staff sales, outstanding balances, tents status) each with CSV export — views + templates + one service module, zero new models.

**Architecture:** All aggregation queries live in `core/reports.py` (one function per report, imported by views to keep views thin). Views in `core/views.py` use `@login_required` for the dashboard and a custom `@admin_required` decorator for all report pages. Templates inherit from `core/base.html` (Tailwind CDN) and live in `core/templates/core/`. CSV export is handled inline in each view via Python's stdlib `csv` module with `?export=csv` query param. No new migrations — this phase is views only.

**Tech Stack:** Django 4.2 LTS, Python 3.11+, Tailwind CSS CDN, Python `csv` stdlib. Baseline: 97 tests (39 core + 31 rentals + 27 printing). Target: ~152 tests after Phase 4.

**Scope note — inquiries deferred:** The dashboard "Open Inquiries" tile and the "Inquiry Funnel" report both require the `Inquiry` model (Phase 5). They appear as explicit placeholders in this phase and will be wired in Phase 5.

---

## 1. File & Folder Layout

```
D:\System_Project\
config/
└── settings.py              MODIFY — change LOGIN_REDIRECT_URL to '/'
└── urls.py                  MODIFY — include core.urls at path ''

core/
├── reports.py               CREATE — all aggregation functions
├── urls.py                  CREATE — URL routes for core
├── views.py                 MODIFY — add dashboard + 5 report views + helpers
├── tests/
│   ├── __init__.py          existing
│   ├── test_models.py       existing, unchanged
│   ├── test_reports.py      CREATE — unit tests for reports.py functions
│   └── test_views.py        CREATE — Django test client integration tests
└── templates/
    └── core/
        ├── base.html                     CREATE
        ├── dashboard.html                CREATE
        └── reports/
            ├── sales.html               CREATE
            ├── products.html            CREATE
            ├── staff.html               CREATE
            ├── balances.html            CREATE
            └── tents.html               CREATE
```

`rentals/` and `printing/` are **not modified**. `core/reports.py` imports from both — that is the allowed direction (core owns shared concerns).

---

## 2. Complete Final State of Key Files

### `core/reports.py`

```python
from decimal import Decimal

from django.db import models
from django.db.models import Count, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from core.models import ActivityLog, Payment, Transaction
from printing.models import PrintJob, PrintJobItem
from rentals.models import RentalLineItem, RentalOrder


def get_dashboard_stats(today):
    """Aggregate stats for the dashboard.

    Args:
        today: a date object (pass timezone.now().date() from the caller).

    Returns a dict with:
        today_total, rental_total, printing_total,
        pending_jobs, tents_out, recent_activity (list of 10)
    """
    base_qs = (
        Transaction.objects
        .filter(created_at__date=today)
        .exclude(status=Transaction.Status.VOID)
    )
    rental_total = (
        base_qs.filter(business=Transaction.Business.RENTAL)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    printing_total = (
        base_qs.filter(business=Transaction.Business.PRINTING)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    pending_jobs = PrintJob.objects.filter(
        status__in=[PrintJob.Status.PENDING, PrintJob.Status.IN_PROGRESS]
    ).count()
    tents_out = RentalOrder.objects.filter(
        status__in=[RentalOrder.Status.OUT, RentalOrder.Status.OVERDUE]
    ).count()
    recent_activity = list(
        ActivityLog.objects.select_related('user').order_by('-timestamp', '-pk')[:10]
    )
    return {
        'today_total': rental_total + printing_total,
        'rental_total': rental_total,
        'printing_total': printing_total,
        'pending_jobs': pending_jobs,
        'tents_out': tents_out,
        'recent_activity': recent_activity,
    }


def get_sales_report(date_from, date_to):
    """Sales totals and transaction list for a date range (void excluded).

    Returns a dict with:
        combined_total, rental_total, printing_total, transactions (queryset)
    """
    qs = (
        Transaction.objects
        .filter(created_at__date__gte=date_from, created_at__date__lte=date_to)
        .exclude(status=Transaction.Status.VOID)
    )
    combined = qs.aggregate(t=Sum('total'))['t'] or Decimal('0')
    rental = (
        qs.filter(business=Transaction.Business.RENTAL)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    printing = (
        qs.filter(business=Transaction.Business.PRINTING)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    txns = qs.select_related('customer', 'staff').order_by('-created_at')
    return {
        'combined_total': combined,
        'rental_total': rental,
        'printing_total': printing,
        'transactions': txns,
    }


def get_product_breakdown(date_from, date_to):
    """Top 10 printing variants and top 10 tent types by revenue (void excluded).

    Returns a dict with:
        top_print_variants  — list of dicts: variant__label, revenue, units
        top_tent_types      — list of dicts: tent_type__name, revenue, units
    """
    _decimal_field = models.DecimalField(max_digits=12, decimal_places=2)
    top_variants = list(
        PrintJobItem.objects
        .filter(
            job__transaction__created_at__date__gte=date_from,
            job__transaction__created_at__date__lte=date_to,
        )
        .exclude(job__transaction__status=Transaction.Status.VOID)
        .values('variant__label')
        .annotate(revenue=Sum('line_total', output_field=_decimal_field), units=Sum('quantity'))
        .order_by('-revenue')[:10]
    )
    top_tent_types = list(
        RentalLineItem.objects
        .filter(
            order__transaction__created_at__date__gte=date_from,
            order__transaction__created_at__date__lte=date_to,
        )
        .exclude(order__transaction__status=Transaction.Status.VOID)
        .values('tent_type__name')
        .annotate(revenue=Sum('line_total', output_field=_decimal_field), units=Sum('quantity'))
        .order_by('-revenue')[:10]
    )
    return {
        'top_print_variants': top_variants,
        'top_tent_types': top_tent_types,
    }


def get_staff_sales(date_from, date_to):
    """Sales totals grouped by staff member for a date range (void excluded).

    Returns a list of dicts:
        staff__username, staff__first_name, staff__last_name, total, count
    """
    return list(
        Transaction.objects
        .filter(created_at__date__gte=date_from, created_at__date__lte=date_to)
        .exclude(status=Transaction.Status.VOID)
        .values('staff__username', 'staff__first_name', 'staff__last_name')
        .annotate(total=Sum('total'), count=Count('id'))
        .order_by('-total')
    )


def get_outstanding_balances():
    """Transactions with unpaid balances (OPEN or PARTIALLY_PAID, balance_due > 0).

    Annotates each transaction with:
        amount_paid  — sum of payments excluding refunds
        balance_due  — total - amount_paid

    Returns a dict with:
        transactions  (annotated queryset)
        total_outstanding  (Decimal)
    """
    _decimal_field = models.DecimalField(max_digits=10, decimal_places=2)
    paid_subquery = (
        Payment.objects
        .filter(transaction=OuterRef('pk'))
        .exclude(kind=Payment.Kind.REFUND)
        .values('transaction')
        .annotate(paid=Sum('amount'))
        .values('paid')
    )
    qs = (
        Transaction.objects
        .filter(status__in=[Transaction.Status.OPEN, Transaction.Status.PARTIALLY_PAID])
        .annotate(
            amount_paid=Coalesce(
                Subquery(paid_subquery, output_field=_decimal_field),
                Value(Decimal('0'), output_field=_decimal_field),
            )
        )
        .annotate(balance_due=F('total') - F('amount_paid'))
        .filter(balance_due__gt=Decimal('0'))
        .select_related('customer', 'staff')
        .order_by('created_at')
    )
    total_outstanding = (
        qs.aggregate(t=Sum('balance_due'))['t'] or Decimal('0')
    )
    return {'transactions': qs, 'total_outstanding': total_outstanding}


def get_tents_status():
    """Active (out/overdue) rental orders sorted by date_due ascending.

    Returns a dict with:
        orders        (queryset with customer, line_items prefetched)
        overdue_count (int)
    """
    orders = (
        RentalOrder.objects
        .filter(status__in=[RentalOrder.Status.OUT, RentalOrder.Status.OVERDUE])
        .select_related('customer', 'transaction')
        .prefetch_related('line_items__tent_type')
        .order_by('date_due')
    )
    overdue_count = orders.filter(status=RentalOrder.Status.OVERDUE).count()
    return {'orders': orders, 'overdue_count': overdue_count}
```

### `core/views.py` (final state)

```python
import csv
from datetime import date, timedelta
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from core import reports


# ---------------------------------------------------------------------------
# Permission helpers
# ---------------------------------------------------------------------------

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


def _parse_date_range(request, default_days=30):
    """Parse date_from / date_to from GET params.

    Defaults to the last `default_days` days ending today.
    Invalid / missing values fall back to the defaults silently.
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
    return date_from, date_to


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

from django.contrib.auth.decorators import login_required


@login_required
def dashboard(request):
    today = timezone.now().date()
    stats = reports.get_dashboard_stats(today)
    return render(request, 'core/dashboard.html', {'stats': stats})


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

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
```

### `core/urls.py` (new file)

```python
from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('reports/sales/', views.report_sales, name='report_sales'),
    path('reports/products/', views.report_products, name='report_products'),
    path('reports/staff/', views.report_staff, name='report_staff'),
    path('reports/balances/', views.report_balances, name='report_balances'),
    path('reports/tents/', views.report_tents, name='report_tents'),
]
```

---

## 3. Step-by-Step Phase 4 Build

---

### Task 1: URL Routing + Base Template

**Files:**
- Modify: `config/urls.py`
- Modify: `config/settings.py` (LOGIN_REDIRECT_URL)
- Create: `core/urls.py`
- Create: `core/templates/core/base.html`
- Create: `core/templates/core/dashboard.html` (stub — full content in Task 2)

- [ ] **Step 1: Create `core/urls.py`**

```powershell
New-Item -ItemType File D:\System_Project\core\urls.py
```

Write `core/urls.py`:

```python
from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('reports/sales/', views.report_sales, name='report_sales'),
    path('reports/products/', views.report_products, name='report_products'),
    path('reports/staff/', views.report_staff, name='report_staff'),
    path('reports/balances/', views.report_balances, name='report_balances'),
    path('reports/tents/', views.report_tents, name='report_tents'),
]
```

- [ ] **Step 2: Wire core URLs in `config/urls.py`**

Replace the entire file:

```python
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

- [ ] **Step 3: Update LOGIN_REDIRECT_URL in `config/settings.py`**

Change the `LOGIN_REDIRECT_URL` line (near the bottom of the file) from:

```python
LOGIN_REDIRECT_URL = '/admin/'
```

to:

```python
LOGIN_REDIRECT_URL = '/'
```

- [ ] **Step 4: Create template directories**

```powershell
New-Item -ItemType Directory -Force D:\System_Project\core\templates\core\reports
```

- [ ] **Step 5: Create `core/templates/core/base.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Business Management{% endblock %}</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="min-h-screen bg-gray-100">
    <nav class="bg-white shadow-sm border-b border-gray-200">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div class="flex flex-wrap justify-between items-center h-14 gap-4">
                <div class="flex items-center gap-5 text-sm flex-wrap">
                    <a href="{% url 'core:dashboard' %}" class="font-bold text-gray-900 text-base">BizMgmt</a>
                    <a href="{% url 'core:dashboard' %}" class="text-gray-600 hover:text-blue-600">Dashboard</a>
                    {% if request.user.role == 'admin' %}
                    <a href="{% url 'core:report_sales' %}" class="text-gray-600 hover:text-blue-600">Sales</a>
                    <a href="{% url 'core:report_products' %}" class="text-gray-600 hover:text-blue-600">Products</a>
                    <a href="{% url 'core:report_staff' %}" class="text-gray-600 hover:text-blue-600">Staff</a>
                    <a href="{% url 'core:report_balances' %}" class="text-gray-600 hover:text-blue-600">Balances</a>
                    <a href="{% url 'core:report_tents' %}" class="text-gray-600 hover:text-blue-600">Tents</a>
                    <a href="/admin/" class="text-blue-600 hover:underline">Admin</a>
                    {% endif %}
                </div>
                <div class="flex items-center gap-4 text-sm text-gray-600">
                    <span>{{ request.user.username }}</span>
                    <a href="{% url 'logout' %}" class="hover:text-gray-900">Logout</a>
                </div>
            </div>
        </div>
    </nav>
    <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

- [ ] **Step 6: Add stub dashboard view to `core/views.py`**

Replace the entire file with:

```python
import csv
from datetime import date, timedelta
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from core import reports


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


def _parse_date_range(request, default_days=30):
    """Parse date_from / date_to from GET params.

    Defaults to the last `default_days` days ending today.
    Invalid / missing values fall back to the defaults silently.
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
    return date_from, date_to


@login_required
def dashboard(request):
    today = timezone.now().date()
    stats = reports.get_dashboard_stats(today)
    return render(request, 'core/dashboard.html', {'stats': stats})


# Report views added in Tasks 3–7.
# Placeholder stubs so URLs resolve during development:

@admin_required
def report_sales(request):
    return HttpResponse('Sales report — coming in Task 3')


@admin_required
def report_products(request):
    return HttpResponse('Products report — coming in Task 4')


@admin_required
def report_staff(request):
    return HttpResponse('Staff report — coming in Task 5')


@admin_required
def report_balances(request):
    return HttpResponse('Balances report — coming in Task 6')


@admin_required
def report_tents(request):
    return HttpResponse('Tents report — coming in Task 7')
```

- [ ] **Step 7: Create `core/reports.py` (stub only — functions added in Tasks 2–7)**

```python
# core/reports.py
# Report functions are added incrementally in Tasks 2–7.
# Final state documented in Section 2 of this plan.
```

- [ ] **Step 8: Verify existing tests still pass**

```powershell
cd D:\System_Project; .\venv\Scripts\Activate.ps1; python manage.py test -v 2
```

Expected: 97 tests pass, 0 failures.

Also run system check:

```powershell
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 9: Commit**

```powershell
git add core/urls.py core/views.py core/reports.py config/urls.py config/settings.py core/templates/
git commit -m "feat(core): add URL routing, base template, and view scaffolding for Phase 4"
```

---

### Task 2: Dashboard View + Tests

**Files:**
- Modify: `core/reports.py` — add `get_dashboard_stats()`
- Modify: `core/views.py` — dashboard view already stubbed; no change needed
- Create: `core/templates/core/dashboard.html` — full content
- Create: `core/tests/test_reports.py`
- Create: `core/tests/test_views.py`

- [ ] **Step 1: Create test files**

```powershell
New-Item -ItemType File D:\System_Project\core\tests\test_reports.py
New-Item -ItemType File D:\System_Project\core\tests\test_views.py
```

- [ ] **Step 2: Write failing tests in `core/tests/test_reports.py`**

```python
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone

from core.models import ActivityLog, Customer, Transaction, User
from printing.models import PrintJob
from rentals.models import (
    Customer as _,  # already imported via core
    RentalOrder, TentType,
)


def _make_transaction(business='rental', total='100.00', status='paid',
                      customer=None, staff=None):
    """Helper: create a Transaction with consistent subtotal/tax/total."""
    return Transaction.objects.create(
        business=business,
        subtotal=Decimal(total),
        tax_amount=Decimal('0.00'),
        total=Decimal(total),
        status=status,
        customer=customer,
        staff=staff,
    )


class DashboardStatsTest(TestCase):
    def setUp(self):
        self.today = timezone.now().date()
        self.customer = Customer.objects.create(name='Test', phone='09170000000')

    def test_empty_database_returns_zeros(self):
        from core.reports import get_dashboard_stats
        stats = get_dashboard_stats(self.today)
        self.assertEqual(stats['today_total'], Decimal('0'))
        self.assertEqual(stats['rental_total'], Decimal('0'))
        self.assertEqual(stats['printing_total'], Decimal('0'))
        self.assertEqual(stats['pending_jobs'], 0)
        self.assertEqual(stats['tents_out'], 0)
        self.assertEqual(stats['recent_activity'], [])

    def test_today_sales_combined(self):
        from core.reports import get_dashboard_stats
        _make_transaction(business='rental', total='200.00', status='paid')
        _make_transaction(business='printing', total='150.00', status='paid')
        stats = get_dashboard_stats(self.today)
        self.assertEqual(stats['today_total'], Decimal('350.00'))

    def test_today_sales_split_by_business(self):
        from core.reports import get_dashboard_stats
        _make_transaction(business='rental', total='200.00', status='paid')
        _make_transaction(business='printing', total='150.00', status='paid')
        stats = get_dashboard_stats(self.today)
        self.assertEqual(stats['rental_total'], Decimal('200.00'))
        self.assertEqual(stats['printing_total'], Decimal('150.00'))

    def test_void_transactions_excluded_from_today_total(self):
        from core.reports import get_dashboard_stats
        _make_transaction(business='rental', total='500.00', status='void')
        _make_transaction(business='rental', total='100.00', status='paid')
        stats = get_dashboard_stats(self.today)
        self.assertEqual(stats['today_total'], Decimal('100.00'))

    def test_pending_jobs_count(self):
        from core.reports import get_dashboard_stats
        txn1 = _make_transaction(business='printing', total='50.00')
        txn2 = _make_transaction(business='printing', total='50.00')
        txn3 = _make_transaction(business='printing', total='50.00')
        PrintJob.objects.create(transaction=txn1, customer=self.customer,
                                status=PrintJob.Status.PENDING)
        PrintJob.objects.create(transaction=txn2, customer=self.customer,
                                status=PrintJob.Status.IN_PROGRESS)
        PrintJob.objects.create(transaction=txn3, customer=self.customer,
                                status=PrintJob.Status.RELEASED)
        stats = get_dashboard_stats(self.today)
        self.assertEqual(stats['pending_jobs'], 2)  # pending + in_progress only

    def test_tents_out_count(self):
        from core.reports import get_dashboard_stats
        tent = TentType.objects.create(
            name='Frame Tent', total_units=5,
            default_daily_rate=Decimal('500.00'),
            default_deposit=Decimal('1000.00'),
        )
        t1 = _make_transaction(business='rental', total='500.00')
        t2 = _make_transaction(business='rental', total='500.00')
        t3 = _make_transaction(business='rental', total='500.00')
        from django.utils.timezone import now
        RentalOrder.objects.create(
            transaction=t1, customer=self.customer,
            date_out=self.today, date_due=self.today,
            status=RentalOrder.Status.OUT, deposit_amount=Decimal('0'),
        )
        RentalOrder.objects.create(
            transaction=t2, customer=self.customer,
            date_out=self.today, date_due=self.today,
            status=RentalOrder.Status.OVERDUE, deposit_amount=Decimal('0'),
        )
        RentalOrder.objects.create(
            transaction=t3, customer=self.customer,
            date_out=self.today, date_due=self.today,
            status=RentalOrder.Status.RETURNED, deposit_amount=Decimal('0'),
        )
        stats = get_dashboard_stats(self.today)
        self.assertEqual(stats['tents_out'], 2)  # out + overdue only

    def test_recent_activity_limited_to_10(self):
        from core.reports import get_dashboard_stats
        for i in range(15):
            ActivityLog.objects.create(action=f'action_{i}')
        stats = get_dashboard_stats(self.today)
        self.assertEqual(len(stats['recent_activity']), 10)
```

- [ ] **Step 3: Write failing view tests in `core/tests/test_views.py`**

```python
from django.test import TestCase
from django.urls import reverse

from core.models import Customer, Transaction, User
from decimal import Decimal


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
```

- [ ] **Step 4: Run tests — expect failure**

```powershell
cd D:\System_Project; .\venv\Scripts\Activate.ps1
python manage.py test core.tests.test_reports.DashboardStatsTest core.tests.test_views.DashboardViewTest -v 2
```

Expected: `ImportError` — `get_dashboard_stats` not defined yet, plus template not found.

- [ ] **Step 5: Add `get_dashboard_stats` to `core/reports.py`**

Replace the entire file with:

```python
from decimal import Decimal

from django.db import models
from django.db.models import Count, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from core.models import ActivityLog, Payment, Transaction
from printing.models import PrintJob, PrintJobItem
from rentals.models import RentalLineItem, RentalOrder


def get_dashboard_stats(today):
    """Aggregate stats for the dashboard.

    Args:
        today: a date object (pass timezone.now().date() from the caller).

    Returns a dict with:
        today_total, rental_total, printing_total,
        pending_jobs, tents_out, recent_activity (list of 10)
    """
    base_qs = (
        Transaction.objects
        .filter(created_at__date=today)
        .exclude(status=Transaction.Status.VOID)
    )
    rental_total = (
        base_qs.filter(business=Transaction.Business.RENTAL)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    printing_total = (
        base_qs.filter(business=Transaction.Business.PRINTING)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    pending_jobs = PrintJob.objects.filter(
        status__in=[PrintJob.Status.PENDING, PrintJob.Status.IN_PROGRESS]
    ).count()
    tents_out = RentalOrder.objects.filter(
        status__in=[RentalOrder.Status.OUT, RentalOrder.Status.OVERDUE]
    ).count()
    recent_activity = list(
        ActivityLog.objects.select_related('user').order_by('-timestamp', '-pk')[:10]
    )
    return {
        'today_total': rental_total + printing_total,
        'rental_total': rental_total,
        'printing_total': printing_total,
        'pending_jobs': pending_jobs,
        'tents_out': tents_out,
        'recent_activity': recent_activity,
    }


# get_sales_report, get_product_breakdown, get_staff_sales,
# get_outstanding_balances, get_tents_status added in Tasks 3–7.
```

- [ ] **Step 6: Create `core/templates/core/dashboard.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Dashboard — Business Management{% endblock %}
{% block content %}
<h1 class="text-2xl font-bold text-gray-800 mb-6">Dashboard — Today's Summary</h1>

<div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Today's Sales</p>
        <p class="text-2xl font-bold text-gray-900 mt-1">₱{{ stats.today_total }}</p>
    </div>
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Rental Sales</p>
        <p class="text-2xl font-bold text-blue-600 mt-1">₱{{ stats.rental_total }}</p>
    </div>
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Printing Sales</p>
        <p class="text-2xl font-bold text-green-600 mt-1">₱{{ stats.printing_total }}</p>
    </div>
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Pending Jobs</p>
        <p class="text-2xl font-bold text-yellow-600 mt-1">{{ stats.pending_jobs }}</p>
    </div>
</div>

<div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Tents Currently Out</p>
        <p class="text-2xl font-bold text-orange-600 mt-1">{{ stats.tents_out }}</p>
    </div>
    <div class="bg-white rounded-lg shadow-sm p-4 col-span-1 md:col-span-3">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Open Inquiries</p>
        <p class="text-sm text-gray-400 mt-1 italic">Available in Phase 5</p>
    </div>
</div>

<div class="bg-white rounded-lg shadow-sm p-4">
    <h2 class="text-sm font-semibold text-gray-700 mb-3">Recent Activity</h2>
    {% if stats.recent_activity %}
    <ul class="divide-y divide-gray-100 text-sm">
        {% for log in stats.recent_activity %}
        <li class="py-2 flex justify-between gap-4">
            <span class="text-gray-700">{{ log.action }}{% if log.detail %} — {{ log.detail|truncatechars:60 }}{% endif %}</span>
            <span class="text-gray-400 text-xs whitespace-nowrap">{{ log.timestamp|date:"M j, H:i" }}{% if log.user %} · {{ log.user.username }}{% endif %}</span>
        </li>
        {% endfor %}
    </ul>
    {% else %}
    <p class="text-sm text-gray-400">No recent activity.</p>
    {% endif %}
</div>
{% endblock %}
```

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.DashboardStatsTest core.tests.test_views.DashboardViewTest -v 2
```

Expected: 11 tests pass (7 report + 4 view).

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```

Expected: 97 + 11 = 108 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add core/reports.py core/views.py core/templates/ core/tests/test_reports.py core/tests/test_views.py
git commit -m "feat(core): add dashboard view with today's stats"
```

---

### Task 3: Sales Report + CSV + Tests

**Files:**
- Modify: `core/reports.py` — add `get_sales_report()`
- Modify: `core/views.py` — replace `report_sales` stub with full implementation (already in final state above)
- Create: `core/templates/core/reports/sales.html`
- Modify: `core/tests/test_reports.py` — add `SalesReportTest`
- Modify: `core/tests/test_views.py` — add `SalesReportViewTest`

- [ ] **Step 1: Write failing tests — append to `core/tests/test_reports.py`**

Add to the bottom of the file (the existing imports at the top cover these):

```python
from datetime import date, timedelta


class SalesReportTest(TestCase):
    def setUp(self):
        self.today = date.today()
        self.yesterday = self.today - timedelta(days=1)
        self.last_week = self.today - timedelta(days=7)

    def _txn(self, business='rental', total='100.00', status='paid', days_ago=0):
        """Create a transaction and back-date it by `days_ago` days."""
        txn = Transaction.objects.create(
            business=business,
            subtotal=Decimal(total),
            tax_amount=Decimal('0.00'),
            total=Decimal(total),
            status=status,
        )
        if days_ago > 0:
            from django.utils import timezone
            Transaction.objects.filter(pk=txn.pk).update(
                created_at=timezone.now() - timedelta(days=days_ago)
            )
            txn.refresh_from_db()
        return txn

    def test_empty_returns_zeros(self):
        from core.reports import get_sales_report
        data = get_sales_report(self.last_week, self.today)
        self.assertEqual(data['combined_total'], Decimal('0'))
        self.assertEqual(data['rental_total'], Decimal('0'))
        self.assertEqual(data['printing_total'], Decimal('0'))
        self.assertEqual(list(data['transactions']), [])

    def test_totals_correct(self):
        from core.reports import get_sales_report
        self._txn('rental', '200.00', 'paid')
        self._txn('printing', '150.00', 'paid')
        data = get_sales_report(self.last_week, self.today)
        self.assertEqual(data['combined_total'], Decimal('350.00'))

    def test_void_excluded(self):
        from core.reports import get_sales_report
        self._txn('rental', '500.00', 'void')
        self._txn('rental', '100.00', 'paid')
        data = get_sales_report(self.last_week, self.today)
        self.assertEqual(data['combined_total'], Decimal('100.00'))

    def test_split_by_business(self):
        from core.reports import get_sales_report
        self._txn('rental', '300.00', 'paid')
        self._txn('printing', '250.00', 'paid')
        data = get_sales_report(self.last_week, self.today)
        self.assertEqual(data['rental_total'], Decimal('300.00'))
        self.assertEqual(data['printing_total'], Decimal('250.00'))

    def test_date_range_excludes_older_transactions(self):
        from core.reports import get_sales_report
        self._txn('rental', '999.00', 'paid', days_ago=10)  # outside range
        self._txn('rental', '100.00', 'paid', days_ago=0)   # inside range
        data = get_sales_report(self.last_week, self.today)
        self.assertEqual(data['combined_total'], Decimal('100.00'))
```

- [ ] **Step 2: Write failing view tests — append to `core/tests/test_views.py`**

```python
from django.utils import timezone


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
```

- [ ] **Step 3: Run tests — expect failure**

```powershell
python manage.py test core.tests.test_reports.SalesReportTest core.tests.test_views.SalesReportViewTest -v 2
```

Expected: `ImportError` for `get_sales_report` and template not found for the view test.

- [ ] **Step 4: Add `get_sales_report` to `core/reports.py`**

Remove the trailing comment from Task 2 and append after `get_dashboard_stats`:

```python
def get_sales_report(date_from, date_to):
    """Sales totals and transaction list for a date range (void excluded).

    Returns a dict with:
        combined_total, rental_total, printing_total, transactions (queryset)
    """
    qs = (
        Transaction.objects
        .filter(created_at__date__gte=date_from, created_at__date__lte=date_to)
        .exclude(status=Transaction.Status.VOID)
    )
    combined = qs.aggregate(t=Sum('total'))['t'] or Decimal('0')
    rental = (
        qs.filter(business=Transaction.Business.RENTAL)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    printing = (
        qs.filter(business=Transaction.Business.PRINTING)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    txns = qs.select_related('customer', 'staff').order_by('-created_at')
    return {
        'combined_total': combined,
        'rental_total': rental,
        'printing_total': printing,
        'transactions': txns,
    }


# get_product_breakdown, get_staff_sales, get_outstanding_balances,
# get_tents_status added in Tasks 4–7.
```

- [ ] **Step 5: Replace `report_sales` stub in `core/views.py`**

Replace the stub function body with the full implementation (from Section 2 of this plan):

```python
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
```

- [ ] **Step 6: Create `core/templates/core/reports/sales.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Sales Report{% endblock %}
{% block content %}
<div class="flex items-center justify-between mb-6">
    <h1 class="text-2xl font-bold text-gray-800">Sales Report</h1>
    <a href="?date_from={{ date_from }}&date_to={{ date_to }}&export=csv"
       class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded">
        Export CSV
    </a>
</div>

<form method="get" class="bg-white rounded-lg shadow-sm p-4 mb-6 flex flex-wrap gap-4 items-end">
    <div>
        <label class="block text-xs text-gray-500 mb-1">From</label>
        <input type="date" name="date_from" value="{{ date_from }}"
               class="border border-gray-300 rounded px-3 py-2 text-sm">
    </div>
    <div>
        <label class="block text-xs text-gray-500 mb-1">To</label>
        <input type="date" name="date_to" value="{{ date_to }}"
               class="border border-gray-300 rounded px-3 py-2 text-sm">
    </div>
    <button type="submit"
            class="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2 rounded">
        Filter
    </button>
</form>

<div class="grid grid-cols-3 gap-4 mb-6">
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Combined Total</p>
        <p class="text-2xl font-bold text-gray-900 mt-1">₱{{ data.combined_total }}</p>
    </div>
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Rental</p>
        <p class="text-2xl font-bold text-blue-600 mt-1">₱{{ data.rental_total }}</p>
    </div>
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Printing</p>
        <p class="text-2xl font-bold text-green-600 mt-1">₱{{ data.printing_total }}</p>
    </div>
</div>

<div class="bg-white rounded-lg shadow-sm overflow-hidden">
    <table class="w-full text-sm">
        <thead class="bg-gray-50 border-b">
            <tr>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Date</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">ID</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Business</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Customer</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Staff</th>
                <th class="text-right px-4 py-3 text-gray-600 font-medium">Total</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Status</th>
            </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
            {% for txn in data.transactions %}
            <tr class="hover:bg-gray-50">
                <td class="px-4 py-3 text-gray-500">{{ txn.created_at|date:"M j, Y" }}</td>
                <td class="px-4 py-3">TXN-{{ txn.pk }}</td>
                <td class="px-4 py-3">{{ txn.get_business_display }}</td>
                <td class="px-4 py-3">{{ txn.customer.name|default:"—" }}</td>
                <td class="px-4 py-3">{{ txn.staff.username|default:"—" }}</td>
                <td class="px-4 py-3 text-right font-medium">₱{{ txn.total }}</td>
                <td class="px-4 py-3">{{ txn.get_status_display }}</td>
            </tr>
            {% empty %}
            <tr>
                <td colspan="7" class="px-4 py-8 text-center text-gray-400">
                    No transactions in this date range.
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
```

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.SalesReportTest core.tests.test_views.SalesReportViewTest -v 2
```

Expected: 10 tests pass (5 report + 5 view).

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```

Expected: 108 + 10 = 118 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add core/reports.py core/views.py core/templates/core/reports/sales.html core/tests/
git commit -m "feat(core): add sales report with CSV export"
```

---

### Task 4: Product Breakdown Report + CSV + Tests

**Files:**
- Modify: `core/reports.py` — add `get_product_breakdown()`
- Modify: `core/views.py` — replace `report_products` stub
- Create: `core/templates/core/reports/products.html`
- Modify: `core/tests/test_reports.py` — add `ProductBreakdownTest`
- Modify: `core/tests/test_views.py` — add `ProductBreakdownViewTest`

- [ ] **Step 1: Write failing tests — append to `core/tests/test_reports.py`**

Add these imports at the top of the file (after existing imports):

```python
from printing.models import PrintJob, PrintJobItem, Service, ServiceVariant
from rentals.models import RentalLineItem, TentType
```

Then append this class at the bottom:

```python
class ProductBreakdownTest(TestCase):
    def setUp(self):
        self.today = date.today()
        self.date_range = (self.today - timedelta(days=7), self.today)
        self.customer = Customer.objects.create(name='Test', phone='09170000000')

        self.service = Service.objects.create(
            name='Paper Printing', category='paper_printing', unit='per_page'
        )
        self.variant = ServiceVariant.objects.create(
            service=self.service, label='A4 Color', unit_price=Decimal('5.00')
        )
        self.tent = TentType.objects.create(
            name='Frame Tent', total_units=5,
            default_daily_rate=Decimal('500.00'),
            default_deposit=Decimal('1000.00'),
        )

    def _make_print_item(self, quantity=10, unit_price='5.00'):
        txn = Transaction.objects.create(
            business='printing', subtotal=Decimal(unit_price) * quantity,
            tax_amount=Decimal('0'), total=Decimal(unit_price) * quantity,
            status='paid',
        )
        job = PrintJob.objects.create(transaction=txn, customer=self.customer)
        item = PrintJobItem.objects.create(
            job=job, variant=self.variant,
            quantity=quantity, unit_price=Decimal(unit_price),
            line_total=Decimal(unit_price) * quantity,
        )
        return item

    def _make_rental_item(self, quantity=2, days=3, daily_rate='500.00'):
        txn = Transaction.objects.create(
            business='rental',
            subtotal=Decimal(daily_rate) * quantity * days,
            tax_amount=Decimal('0'),
            total=Decimal(daily_rate) * quantity * days,
            status='paid',
        )
        order = RentalOrder.objects.create(
            transaction=txn, customer=self.customer,
            date_out=self.today, date_due=self.today,
            status='returned', deposit_amount=Decimal('0'),
        )
        item = RentalLineItem.objects.create(
            order=order, tent_type=self.tent,
            quantity=quantity, daily_rate=Decimal(daily_rate),
            days=days, line_total=Decimal(daily_rate) * quantity * days,
        )
        return item

    def test_empty_returns_empty_lists(self):
        from core.reports import get_product_breakdown
        data = get_product_breakdown(*self.date_range)
        self.assertEqual(data['top_print_variants'], [])
        self.assertEqual(data['top_tent_types'], [])

    def test_print_variants_aggregated_correctly(self):
        from core.reports import get_product_breakdown
        self._make_print_item(quantity=10, unit_price='5.00')  # revenue = 50
        data = get_product_breakdown(*self.date_range)
        self.assertEqual(len(data['top_print_variants']), 1)
        self.assertEqual(data['top_print_variants'][0]['variant__label'], 'A4 Color')
        self.assertEqual(data['top_print_variants'][0]['revenue'], Decimal('50.00'))
        self.assertEqual(data['top_print_variants'][0]['units'], 10)

    def test_tent_types_aggregated_correctly(self):
        from core.reports import get_product_breakdown
        self._make_rental_item(quantity=2, days=3, daily_rate='500.00')  # revenue = 3000
        data = get_product_breakdown(*self.date_range)
        self.assertEqual(len(data['top_tent_types']), 1)
        self.assertEqual(data['top_tent_types'][0]['tent_type__name'], 'Frame Tent')
        self.assertEqual(data['top_tent_types'][0]['revenue'], Decimal('3000.00'))

    def test_void_transactions_excluded(self):
        from core.reports import get_product_breakdown
        # void transaction — create manually then mark void
        txn = Transaction.objects.create(
            business='printing', subtotal=Decimal('50'),
            tax_amount=Decimal('0'), total=Decimal('50'), status='paid',
        )
        job = PrintJob.objects.create(transaction=txn, customer=self.customer)
        PrintJobItem.objects.create(
            job=job, variant=self.variant,
            quantity=10, unit_price=Decimal('5.00'), line_total=Decimal('50.00'),
        )
        Transaction.objects.filter(pk=txn.pk).update(status='void')
        data = get_product_breakdown(*self.date_range)
        self.assertEqual(data['top_print_variants'], [])

    def test_ordered_by_revenue_desc(self):
        from core.reports import get_product_breakdown
        # Create a second variant with lower revenue
        variant2 = ServiceVariant.objects.create(
            service=self.service, label='A4 BW', unit_price=Decimal('3.00')
        )
        self._make_print_item(quantity=10, unit_price='5.00')   # revenue = 50
        txn = Transaction.objects.create(
            business='printing', subtotal=Decimal('30'),
            tax_amount=Decimal('0'), total=Decimal('30'), status='paid',
        )
        job = PrintJob.objects.create(transaction=txn, customer=self.customer)
        PrintJobItem.objects.create(
            job=job, variant=variant2,
            quantity=10, unit_price=Decimal('3.00'), line_total=Decimal('30.00'),
        )
        data = get_product_breakdown(*self.date_range)
        revenues = [r['revenue'] for r in data['top_print_variants']]
        self.assertEqual(revenues, sorted(revenues, reverse=True))
```

- [ ] **Step 2: Write failing view tests — append to `core/tests/test_views.py`**

```python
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
```

- [ ] **Step 3: Run tests — expect failure**

```powershell
python manage.py test core.tests.test_reports.ProductBreakdownTest core.tests.test_views.ProductBreakdownViewTest -v 2
```

Expected: `ImportError` — `get_product_breakdown` not yet defined.

- [ ] **Step 4: Add `get_product_breakdown` to `core/reports.py`**

Remove the trailing comment from Task 3 and append after `get_sales_report`:

```python
def get_product_breakdown(date_from, date_to):
    """Top 10 printing variants and top 10 tent types by revenue (void excluded).

    Returns a dict with:
        top_print_variants  — list of dicts: variant__label, revenue, units
        top_tent_types      — list of dicts: tent_type__name, revenue, units
    """
    _decimal_field = models.DecimalField(max_digits=12, decimal_places=2)
    top_variants = list(
        PrintJobItem.objects
        .filter(
            job__transaction__created_at__date__gte=date_from,
            job__transaction__created_at__date__lte=date_to,
        )
        .exclude(job__transaction__status=Transaction.Status.VOID)
        .values('variant__label')
        .annotate(revenue=Sum('line_total', output_field=_decimal_field), units=Sum('quantity'))
        .order_by('-revenue')[:10]
    )
    top_tent_types = list(
        RentalLineItem.objects
        .filter(
            order__transaction__created_at__date__gte=date_from,
            order__transaction__created_at__date__lte=date_to,
        )
        .exclude(order__transaction__status=Transaction.Status.VOID)
        .values('tent_type__name')
        .annotate(revenue=Sum('line_total', output_field=_decimal_field), units=Sum('quantity'))
        .order_by('-revenue')[:10]
    )
    return {
        'top_print_variants': top_variants,
        'top_tent_types': top_tent_types,
    }


# get_staff_sales, get_outstanding_balances, get_tents_status added in Tasks 5–7.
```

- [ ] **Step 5: Replace `report_products` stub in `core/views.py`**

```python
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
```

- [ ] **Step 6: Create `core/templates/core/reports/products.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Product Breakdown{% endblock %}
{% block content %}
<div class="flex items-center justify-between mb-6">
    <h1 class="text-2xl font-bold text-gray-800">Product Breakdown</h1>
    <a href="?date_from={{ date_from }}&date_to={{ date_to }}&export=csv"
       class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded">
        Export CSV
    </a>
</div>

<form method="get" class="bg-white rounded-lg shadow-sm p-4 mb-6 flex flex-wrap gap-4 items-end">
    <div>
        <label class="block text-xs text-gray-500 mb-1">From</label>
        <input type="date" name="date_from" value="{{ date_from }}"
               class="border border-gray-300 rounded px-3 py-2 text-sm">
    </div>
    <div>
        <label class="block text-xs text-gray-500 mb-1">To</label>
        <input type="date" name="date_to" value="{{ date_to }}"
               class="border border-gray-300 rounded px-3 py-2 text-sm">
    </div>
    <button type="submit"
            class="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2 rounded">
        Filter
    </button>
</form>

<div class="grid grid-cols-1 md:grid-cols-2 gap-6">
    <div class="bg-white rounded-lg shadow-sm overflow-hidden">
        <div class="px-4 py-3 border-b bg-gray-50">
            <h2 class="text-sm font-semibold text-gray-700">Top Printing Variants</h2>
        </div>
        <table class="w-full text-sm">
            <thead>
                <tr class="border-b">
                    <th class="text-left px-4 py-2 text-gray-500 font-medium">Variant</th>
                    <th class="text-right px-4 py-2 text-gray-500 font-medium">Units</th>
                    <th class="text-right px-4 py-2 text-gray-500 font-medium">Revenue</th>
                </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
                {% for row in data.top_print_variants %}
                <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2">{{ row.variant__label }}</td>
                    <td class="px-4 py-2 text-right">{{ row.units }}</td>
                    <td class="px-4 py-2 text-right font-medium">₱{{ row.revenue }}</td>
                </tr>
                {% empty %}
                <tr><td colspan="3" class="px-4 py-6 text-center text-gray-400">No data.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    <div class="bg-white rounded-lg shadow-sm overflow-hidden">
        <div class="px-4 py-3 border-b bg-gray-50">
            <h2 class="text-sm font-semibold text-gray-700">Top Tent Types</h2>
        </div>
        <table class="w-full text-sm">
            <thead>
                <tr class="border-b">
                    <th class="text-left px-4 py-2 text-gray-500 font-medium">Tent Type</th>
                    <th class="text-right px-4 py-2 text-gray-500 font-medium">Units</th>
                    <th class="text-right px-4 py-2 text-gray-500 font-medium">Revenue</th>
                </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
                {% for row in data.top_tent_types %}
                <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2">{{ row.tent_type__name }}</td>
                    <td class="px-4 py-2 text-right">{{ row.units }}</td>
                    <td class="px-4 py-2 text-right font-medium">₱{{ row.revenue }}</td>
                </tr>
                {% empty %}
                <tr><td colspan="3" class="px-4 py-6 text-center text-gray-400">No data.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>
{% endblock %}
```

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.ProductBreakdownTest core.tests.test_views.ProductBreakdownViewTest -v 2
```

Expected: 9 tests pass (5 report + 4 view).

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```

Expected: 118 + 9 = 127 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add core/reports.py core/views.py core/templates/core/reports/products.html core/tests/
git commit -m "feat(core): add product breakdown report with CSV export"
```

---

### Task 5: Staff Sales Report + CSV + Tests

**Files:**
- Modify: `core/reports.py` — add `get_staff_sales()`
- Modify: `core/views.py` — replace `report_staff` stub
- Create: `core/templates/core/reports/staff.html`
- Modify: `core/tests/test_reports.py` — add `StaffSalesTest`
- Modify: `core/tests/test_views.py` — add `StaffSalesViewTest`

- [ ] **Step 1: Write failing tests — append to `core/tests/test_reports.py`**

```python
class StaffSalesTest(TestCase):
    def setUp(self):
        self.today = date.today()
        self.date_range = (self.today - timedelta(days=7), self.today)
        self.alice = User.objects.create_user(
            username='alice', password='pass', role='staff',
            first_name='Alice', last_name='Smith',
        )
        self.bob = User.objects.create_user(
            username='bob', password='pass', role='staff',
        )

    def _txn(self, staff, total='100.00', status='paid'):
        return Transaction.objects.create(
            business='printing',
            subtotal=Decimal(total), tax_amount=Decimal('0'), total=Decimal(total),
            status=status, staff=staff,
        )

    def test_empty_returns_empty_list(self):
        from core.reports import get_staff_sales
        result = get_staff_sales(*self.date_range)
        self.assertEqual(result, [])

    def test_grouped_by_staff(self):
        from core.reports import get_staff_sales
        self._txn(self.alice, '200.00')
        self._txn(self.alice, '100.00')
        self._txn(self.bob, '150.00')
        result = get_staff_sales(*self.date_range)
        self.assertEqual(len(result), 2)
        alice_row = next(r for r in result if r['staff__username'] == 'alice')
        self.assertEqual(alice_row['total'], Decimal('300.00'))
        self.assertEqual(alice_row['count'], 2)

    def test_void_excluded(self):
        from core.reports import get_staff_sales
        self._txn(self.alice, '500.00', status='void')
        self._txn(self.alice, '100.00', status='paid')
        result = get_staff_sales(*self.date_range)
        alice_row = next(r for r in result if r['staff__username'] == 'alice')
        self.assertEqual(alice_row['total'], Decimal('100.00'))

    def test_ordered_by_total_desc(self):
        from core.reports import get_staff_sales
        self._txn(self.bob, '50.00')
        self._txn(self.alice, '300.00')
        result = get_staff_sales(*self.date_range)
        totals = [r['total'] for r in result]
        self.assertEqual(totals, sorted(totals, reverse=True))
```

- [ ] **Step 2: Write failing view tests — append to `core/tests/test_views.py`**

```python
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
```

- [ ] **Step 3: Run tests — expect failure**

```powershell
python manage.py test core.tests.test_reports.StaffSalesTest core.tests.test_views.StaffSalesViewTest -v 2
```

Expected: `ImportError` — `get_staff_sales` not defined.

- [ ] **Step 4: Add `get_staff_sales` to `core/reports.py`**

Remove the trailing comment from Task 4 and append after `get_product_breakdown`:

```python
def get_staff_sales(date_from, date_to):
    """Sales totals grouped by staff member for a date range (void excluded).

    Returns a list of dicts:
        staff__username, staff__first_name, staff__last_name, total, count
    Ordered by total descending.
    """
    return list(
        Transaction.objects
        .filter(created_at__date__gte=date_from, created_at__date__lte=date_to)
        .exclude(status=Transaction.Status.VOID)
        .values('staff__username', 'staff__first_name', 'staff__last_name')
        .annotate(total=Sum('total'), count=Count('id'))
        .order_by('-total')
    )


# get_outstanding_balances, get_tents_status added in Tasks 6–7.
```

- [ ] **Step 5: Replace `report_staff` stub in `core/views.py`**

```python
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
```

- [ ] **Step 6: Create `core/templates/core/reports/staff.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Staff Sales{% endblock %}
{% block content %}
<div class="flex items-center justify-between mb-6">
    <h1 class="text-2xl font-bold text-gray-800">Staff Sales</h1>
    <a href="?date_from={{ date_from }}&date_to={{ date_to }}&export=csv"
       class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded">
        Export CSV
    </a>
</div>

<form method="get" class="bg-white rounded-lg shadow-sm p-4 mb-6 flex flex-wrap gap-4 items-end">
    <div>
        <label class="block text-xs text-gray-500 mb-1">From</label>
        <input type="date" name="date_from" value="{{ date_from }}"
               class="border border-gray-300 rounded px-3 py-2 text-sm">
    </div>
    <div>
        <label class="block text-xs text-gray-500 mb-1">To</label>
        <input type="date" name="date_to" value="{{ date_to }}"
               class="border border-gray-300 rounded px-3 py-2 text-sm">
    </div>
    <button type="submit"
            class="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2 rounded">
        Filter
    </button>
</form>

<div class="bg-white rounded-lg shadow-sm overflow-hidden">
    <table class="w-full text-sm">
        <thead class="bg-gray-50 border-b">
            <tr>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Username</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Name</th>
                <th class="text-right px-4 py-3 text-gray-600 font-medium">Transactions</th>
                <th class="text-right px-4 py-3 text-gray-600 font-medium">Total</th>
            </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
            {% for row in rows %}
            <tr class="hover:bg-gray-50">
                <td class="px-4 py-3">{{ row.staff__username|default:"(no staff)" }}</td>
                <td class="px-4 py-3 text-gray-500">
                    {{ row.staff__first_name }} {{ row.staff__last_name }}
                </td>
                <td class="px-4 py-3 text-right">{{ row.count }}</td>
                <td class="px-4 py-3 text-right font-medium">₱{{ row.total }}</td>
            </tr>
            {% empty %}
            <tr>
                <td colspan="4" class="px-4 py-8 text-center text-gray-400">
                    No transactions in this date range.
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
```

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.StaffSalesTest core.tests.test_views.StaffSalesViewTest -v 2
```

Expected: 8 tests pass (4 report + 4 view).

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```

Expected: 127 + 8 = 135 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add core/reports.py core/views.py core/templates/core/reports/staff.html core/tests/
git commit -m "feat(core): add staff sales report with CSV export"
```

---

### Task 6: Outstanding Balances Report + CSV + Tests

**Files:**
- Modify: `core/reports.py` — add `get_outstanding_balances()`
- Modify: `core/views.py` — replace `report_balances` stub
- Create: `core/templates/core/reports/balances.html`
- Modify: `core/tests/test_reports.py` — add `OutstandingBalancesTest`
- Modify: `core/tests/test_views.py` — add `BalancesViewTest`

- [ ] **Step 1: Write failing tests — append to `core/tests/test_reports.py`**

```python
from core.models import Payment


class OutstandingBalancesTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name='Test', phone='09170000000')

    def _txn(self, total='500.00', status='partially_paid'):
        return Transaction.objects.create(
            business='rental',
            subtotal=Decimal(total), tax_amount=Decimal('0'), total=Decimal(total),
            status=status, customer=self.customer,
        )

    def _pay(self, txn, amount='200.00', kind='payment'):
        return Payment.objects.create(transaction=txn, amount=Decimal(amount), kind=kind)

    def test_empty_returns_empty(self):
        from core.reports import get_outstanding_balances
        data = get_outstanding_balances()
        self.assertEqual(list(data['transactions']), [])
        self.assertEqual(data['total_outstanding'], Decimal('0'))

    def test_fully_paid_transaction_not_included(self):
        from core.reports import get_outstanding_balances
        txn = self._txn('200.00', status='paid')
        self._pay(txn, '200.00')
        data = get_outstanding_balances()
        self.assertEqual(list(data['transactions']), [])

    def test_partial_payment_included(self):
        from core.reports import get_outstanding_balances
        txn = self._txn('500.00', status='partially_paid')
        self._pay(txn, '200.00')
        data = get_outstanding_balances()
        txn_list = list(data['transactions'])
        self.assertEqual(len(txn_list), 1)
        self.assertEqual(txn_list[0].balance_due, Decimal('300.00'))

    def test_refund_reduces_amount_paid(self):
        from core.reports import get_outstanding_balances
        txn = self._txn('500.00', status='partially_paid')
        self._pay(txn, '400.00', kind='payment')
        self._pay(txn, '100.00', kind='refund')   # refund reduces effective paid
        data = get_outstanding_balances()
        txn_list = list(data['transactions'])
        self.assertEqual(len(txn_list), 1)
        # amount_paid = 400 (refund excluded); balance_due = 500 - 400 = 100
        self.assertEqual(txn_list[0].balance_due, Decimal('100.00'))

    def test_total_outstanding_is_sum_of_all_balances(self):
        from core.reports import get_outstanding_balances
        txn1 = self._txn('500.00', status='partially_paid')
        txn2 = self._txn('300.00', status='partially_paid')
        self._pay(txn1, '200.00')   # balance 300
        self._pay(txn2, '100.00')   # balance 200
        data = get_outstanding_balances()
        self.assertEqual(data['total_outstanding'], Decimal('500.00'))
```

- [ ] **Step 2: Write failing view tests — append to `core/tests/test_views.py`**

```python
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
```

- [ ] **Step 3: Run tests — expect failure**

```powershell
python manage.py test core.tests.test_reports.OutstandingBalancesTest core.tests.test_views.BalancesViewTest -v 2
```

Expected: `ImportError` — `get_outstanding_balances` not defined.

- [ ] **Step 4: Add `get_outstanding_balances` to `core/reports.py`**

Remove the trailing comment from Task 5 and append after `get_staff_sales`:

```python
def get_outstanding_balances():
    """Transactions with remaining unpaid balances (OPEN or PARTIALLY_PAID).

    Annotates each transaction with:
        amount_paid  — sum of payment amounts excluding refunds
        balance_due  — total - amount_paid

    Filters to only rows where balance_due > 0.
    Returns a dict with 'transactions' (annotated queryset) and 'total_outstanding'.
    """
    _decimal_field = models.DecimalField(max_digits=10, decimal_places=2)
    paid_subquery = (
        Payment.objects
        .filter(transaction=OuterRef('pk'))
        .exclude(kind=Payment.Kind.REFUND)
        .values('transaction')
        .annotate(paid=Sum('amount'))
        .values('paid')
    )
    qs = (
        Transaction.objects
        .filter(status__in=[Transaction.Status.OPEN, Transaction.Status.PARTIALLY_PAID])
        .annotate(
            amount_paid=Coalesce(
                Subquery(paid_subquery, output_field=_decimal_field),
                Value(Decimal('0'), output_field=_decimal_field),
            )
        )
        .annotate(balance_due=F('total') - F('amount_paid'))
        .filter(balance_due__gt=Decimal('0'))
        .select_related('customer', 'staff')
        .order_by('created_at')
    )
    total_outstanding = qs.aggregate(t=Sum('balance_due'))['t'] or Decimal('0')
    return {'transactions': qs, 'total_outstanding': total_outstanding}


# get_tents_status added in Task 7.
```

- [ ] **Step 5: Replace `report_balances` stub in `core/views.py`**

```python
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
```

- [ ] **Step 6: Create `core/templates/core/reports/balances.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Outstanding Balances{% endblock %}
{% block content %}
<div class="flex items-center justify-between mb-6">
    <h1 class="text-2xl font-bold text-gray-800">Outstanding Balances</h1>
    <a href="?export=csv"
       class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded">
        Export CSV
    </a>
</div>

<div class="bg-white rounded-lg shadow-sm p-4 mb-6 inline-flex gap-4 items-center">
    <span class="text-sm text-gray-500">Total Outstanding:</span>
    <span class="text-xl font-bold text-red-600">₱{{ data.total_outstanding }}</span>
</div>

<div class="bg-white rounded-lg shadow-sm overflow-hidden">
    <table class="w-full text-sm">
        <thead class="bg-gray-50 border-b">
            <tr>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Date</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">ID</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Business</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Customer</th>
                <th class="text-right px-4 py-3 text-gray-600 font-medium">Total</th>
                <th class="text-right px-4 py-3 text-gray-600 font-medium">Paid</th>
                <th class="text-right px-4 py-3 text-gray-600 font-medium">Balance Due</th>
            </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
            {% for txn in data.transactions %}
            <tr class="hover:bg-gray-50">
                <td class="px-4 py-3 text-gray-500">{{ txn.created_at|date:"M j, Y" }}</td>
                <td class="px-4 py-3">TXN-{{ txn.pk }}</td>
                <td class="px-4 py-3">{{ txn.get_business_display }}</td>
                <td class="px-4 py-3">{{ txn.customer.name|default:"—" }}</td>
                <td class="px-4 py-3 text-right">₱{{ txn.total }}</td>
                <td class="px-4 py-3 text-right">₱{{ txn.amount_paid }}</td>
                <td class="px-4 py-3 text-right font-bold text-red-600">₱{{ txn.balance_due }}</td>
            </tr>
            {% empty %}
            <tr>
                <td colspan="7" class="px-4 py-8 text-center text-gray-400">
                    No outstanding balances.
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
```

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.OutstandingBalancesTest core.tests.test_views.BalancesViewTest -v 2
```

Expected: 9 tests pass (5 report + 4 view).

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```

Expected: 135 + 9 = 144 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add core/reports.py core/views.py core/templates/core/reports/balances.html core/tests/
git commit -m "feat(core): add outstanding balances report with CSV export"
```

---

### Task 7: Tents Status Report + CSV + Tests

**Files:**
- Modify: `core/reports.py` — add `get_tents_status()` (final function)
- Modify: `core/views.py` — replace `report_tents` stub (final state)
- Create: `core/templates/core/reports/tents.html`
- Modify: `core/tests/test_reports.py` — add `TentsStatusTest`
- Modify: `core/tests/test_views.py` — add `TentsViewTest`

- [ ] **Step 1: Write failing tests — append to `core/tests/test_reports.py`**

```python
class TentsStatusTest(TestCase):
    def setUp(self):
        self.today = date.today()
        self.customer = Customer.objects.create(name='Test', phone='09170000000')
        self.tent = TentType.objects.create(
            name='Frame Tent', total_units=10,
            default_daily_rate=Decimal('500.00'),
            default_deposit=Decimal('1000.00'),
        )

    def _order(self, status):
        txn = Transaction.objects.create(
            business='rental', subtotal=Decimal('500'), tax_amount=Decimal('0'),
            total=Decimal('500'), status='paid',
        )
        return RentalOrder.objects.create(
            transaction=txn, customer=self.customer,
            date_out=self.today, date_due=self.today,
            status=status, deposit_amount=Decimal('0'),
        )

    def test_empty_returns_empty_orders(self):
        from core.reports import get_tents_status
        data = get_tents_status()
        self.assertEqual(list(data['orders']), [])
        self.assertEqual(data['overdue_count'], 0)

    def test_out_and_overdue_included(self):
        from core.reports import get_tents_status
        self._order(RentalOrder.Status.OUT)
        self._order(RentalOrder.Status.OVERDUE)
        data = get_tents_status()
        self.assertEqual(len(list(data['orders'])), 2)

    def test_returned_and_closed_not_included(self):
        from core.reports import get_tents_status
        self._order(RentalOrder.Status.RETURNED)
        self._order(RentalOrder.Status.CLOSED)
        data = get_tents_status()
        self.assertEqual(list(data['orders']), [])

    def test_overdue_count_correct(self):
        from core.reports import get_tents_status
        self._order(RentalOrder.Status.OUT)
        self._order(RentalOrder.Status.OVERDUE)
        self._order(RentalOrder.Status.OVERDUE)
        data = get_tents_status()
        self.assertEqual(data['overdue_count'], 2)
```

- [ ] **Step 2: Write failing view tests — append to `core/tests/test_views.py`**

```python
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
```

- [ ] **Step 3: Run tests — expect failure**

```powershell
python manage.py test core.tests.test_reports.TentsStatusTest core.tests.test_views.TentsViewTest -v 2
```

Expected: `ImportError` — `get_tents_status` not defined.

- [ ] **Step 4: Add `get_tents_status` to `core/reports.py`** (this is the final function)

Remove the trailing comment from Task 6 and append after `get_outstanding_balances`:

```python
def get_tents_status():
    """Active (out/overdue) rental orders sorted by date_due ascending.

    Returns a dict with:
        orders        (queryset — customer and line_items prefetched)
        overdue_count (int)
    """
    orders = (
        RentalOrder.objects
        .filter(status__in=[RentalOrder.Status.OUT, RentalOrder.Status.OVERDUE])
        .select_related('customer', 'transaction')
        .prefetch_related('line_items__tent_type')
        .order_by('date_due')
    )
    overdue_count = orders.filter(status=RentalOrder.Status.OVERDUE).count()
    return {'orders': orders, 'overdue_count': overdue_count}
```

- [ ] **Step 5: Replace `report_tents` stub in `core/views.py`** (final state)

```python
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
```

- [ ] **Step 6: Create `core/templates/core/reports/tents.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Tents Status{% endblock %}
{% block content %}
<div class="flex items-center justify-between mb-6">
    <h1 class="text-2xl font-bold text-gray-800">Tents Currently Out / Overdue</h1>
    <a href="?export=csv"
       class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded">
        Export CSV
    </a>
</div>

{% if data.overdue_count %}
<div class="bg-red-50 border border-red-200 text-red-700 rounded-lg px-4 py-3 mb-6 text-sm">
    ⚠ {{ data.overdue_count }} order{{ data.overdue_count|pluralize }} overdue.
</div>
{% endif %}

<div class="bg-white rounded-lg shadow-sm overflow-hidden">
    <table class="w-full text-sm">
        <thead class="bg-gray-50 border-b">
            <tr>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Order</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Customer</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Tents</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Date Out</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Date Due</th>
                <th class="text-left px-4 py-3 text-gray-600 font-medium">Status</th>
            </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
            {% for order in data.orders %}
            <tr class="hover:bg-gray-50 {% if order.status == 'overdue' %}bg-red-50{% endif %}">
                <td class="px-4 py-3">#{{ order.pk }}</td>
                <td class="px-4 py-3">{{ order.customer.name }}</td>
                <td class="px-4 py-3 text-gray-500">
                    {% for item in order.line_items.all %}
                        {{ item.quantity }}× {{ item.tent_type.name }}{% if not forloop.last %}, {% endif %}
                    {% endfor %}
                </td>
                <td class="px-4 py-3">{{ order.date_out|date:"M j, Y" }}</td>
                <td class="px-4 py-3">{{ order.date_due|date:"M j, Y" }}</td>
                <td class="px-4 py-3">
                    <span class="{% if order.status == 'overdue' %}text-red-600 font-semibold{% else %}text-gray-700{% endif %}">
                        {{ order.get_status_display }}
                    </span>
                </td>
            </tr>
            {% empty %}
            <tr>
                <td colspan="6" class="px-4 py-8 text-center text-gray-400">
                    No tents currently out.
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
```

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.TentsStatusTest core.tests.test_views.TentsViewTest -v 2
```

Expected: 8 tests pass (4 report + 4 view).

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```

Expected: 144 + 8 = 152 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add core/reports.py core/views.py core/templates/core/reports/tents.html core/tests/
git commit -m "feat(core): add tents status report with CSV export"
```

---

### Task 8: Final Phase 4 Verification

- [ ] **Step 1: Full test suite**

```powershell
cd D:\System_Project; .\venv\Scripts\Activate.ps1; python manage.py test -v 2
```

Expected: 152 tests pass, 0 failures, 0 errors.

- [ ] **Step 2: System check**

```powershell
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 3: Smoke-test the server**

```powershell
python manage.py runserver 8000
```

Open `http://127.0.0.1:8000/` — should redirect to login, then after login land on the dashboard. Verify nav shows report links for admin. Test CSV download on at least one report.

- [ ] **Step 4: Verify migration state (no pending migrations)**

```powershell
python manage.py migrate --check
```

Expected: exits 0 (no pending migrations — Phase 4 adds no models).

- [ ] **Step 5: Final commit**

```powershell
git add .
git commit -m "chore: Phase 4 dashboard & reporting complete — dashboard + 5 reports + CSV export"
```

---

## Self-Review: Spec Coverage Check

| Spec requirement | Task | Status |
|---|---|---|
| §4 Dashboard: today's sales (combined + split by business) | Task 2 | ✅ |
| §4 Dashboard: pending print jobs | Task 2 | ✅ |
| §4 Dashboard: tents currently out | Task 2 | ✅ |
| §4 Dashboard: open inquiries | — | ⏳ Deferred to Phase 5 (placeholder in UI) |
| §4 Dashboard: recent activity | Task 2 | ✅ |
| §9 Sales total by date range — combined | Task 3 | ✅ |
| §9 Sales total by date range — split by business | Task 3 | ✅ |
| §9 Breakdown by service/product | Task 4 | ✅ |
| §9 Sales by staff member | Task 5 | ✅ |
| §9 Outstanding balances | Task 6 | ✅ |
| §9 Tents currently out / overdue | Task 7 | ✅ |
| §9 Inquiry funnel report | — | ⏳ Deferred to Phase 5 (Inquiry model not yet built) |
| §9 CSV export for all reports | Tasks 3–7 | ✅ |
| Void transactions excluded from all reports | Tasks 2–7 | ✅ |
| Permission: staff cannot view full reports; admin can | Tasks 3–7 (`@admin_required`) | ✅ |
| Dashboard: all authenticated staff can view | Task 2 (`@login_required`) | ✅ |
| LOGIN_REDIRECT_URL → dashboard after login | Task 1 | ✅ |
| No new models / migrations | All tasks | ✅ |
| `rentals` and `printing` not modified | All tasks | ✅ |
