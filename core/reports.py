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
    from website.models import Inquiry
    open_inquiries = Inquiry.objects.filter(status='new').count()
    return {
        'today_total': rental_total + printing_total,
        'rental_total': rental_total,
        'printing_total': printing_total,
        'pending_jobs': pending_jobs,
        'tents_out': tents_out,
        'recent_activity': recent_activity,
        'open_inquiries': open_inquiries,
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


def get_tents_status():
    """Active (out/overdue) rental orders sorted by date_due ascending.

    Materialises the queryset to a list so overdue_count is computed in Python
    rather than issuing a second DB query.

    Returns a dict with:
        orders        (list — customer and line_items prefetched)
        overdue_count (int)
    """
    orders = list(
        RentalOrder.objects
        .filter(status__in=[RentalOrder.Status.OUT, RentalOrder.Status.OVERDUE])
        .select_related('customer', 'transaction')
        .prefetch_related('line_items__tent_type')
        .order_by('date_due')
    )
    overdue_count = sum(1 for o in orders if o.status == RentalOrder.Status.OVERDUE)
    return {'orders': orders, 'overdue_count': overdue_count}


def get_inquiry_funnel(date_from, date_to):
    """Inquiry counts by status and conversion rate for a date range.

    Returns a dict with:
        counts          — dict keyed by status string: new, contacted, converted, closed
        total           — total inquiries in range
        conversion_rate — Decimal percentage (converted / total * 100)
    """
    from website.models import Inquiry
    qs = Inquiry.objects.filter(
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    )
    total = qs.count()
    statuses = ['new', 'contacted', 'converted', 'closed']
    counts = {status: qs.filter(status=status).count() for status in statuses}
    converted = counts['converted']
    conversion_rate = (
        Decimal(converted) / Decimal(total) * 100
        if total > 0 else Decimal('0')
    )
    return {
        'counts': counts,
        'total': total,
        'conversion_rate': conversion_rate,
    }
