from decimal import Decimal
from datetime import date
from django.test import TestCase
from django.utils import timezone

from core.models import ActivityLog, Customer, Transaction, User
from printing.models import PrintJob
from rentals.models import RentalOrder, TentType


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
