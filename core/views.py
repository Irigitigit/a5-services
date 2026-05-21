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
