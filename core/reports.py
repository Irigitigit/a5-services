from decimal import Decimal

from django.db.models import Sum

from core.models import ActivityLog, Transaction
from printing.models import PrintJob
from rentals.models import RentalOrder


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
