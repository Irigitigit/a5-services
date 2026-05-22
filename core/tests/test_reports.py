from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone

from core.models import ActivityLog, Customer, Payment, Transaction, User
from printing.models import PrintJob, PrintJobItem, Service, ServiceVariant
from rentals.models import RentalLineItem, RentalOrder, TentType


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
        self.assertEqual(stats['open_inquiries'], 0)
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
        # Most recent 10: action_5 through action_14; ordering is -pk so first is action_14
        self.assertEqual(stats['recent_activity'][0].action, 'action_14')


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


class InquiryFunnelTest(TestCase):
    def _make_inquiry(self, status, days_ago=0):
        from django.utils import timezone
        from datetime import timedelta
        from website.models import Inquiry
        created = timezone.now() - timedelta(days=days_ago)
        inq = Inquiry.objects.create(
            name='Test', phone='0917',
            service_interested=Inquiry.ServiceInterested.RENTAL,
            message='test',
            status=status,
        )
        # force created_at to the desired date
        Inquiry.objects.filter(pk=inq.pk).update(created_at=created)
        return inq

    def test_empty_range_returns_zeros(self):
        from core.reports import get_inquiry_funnel
        from datetime import date
        result = get_inquiry_funnel(date.today(), date.today())
        self.assertEqual(result['total'], 0)
        self.assertEqual(result['conversion_rate'], Decimal('0'))

    def test_counts_by_status(self):
        from core.reports import get_inquiry_funnel
        from datetime import date
        self._make_inquiry('new')
        self._make_inquiry('new')
        self._make_inquiry('contacted')
        self._make_inquiry('converted')
        result = get_inquiry_funnel(date.today(), date.today())
        self.assertEqual(result['counts']['new'], 2)
        self.assertEqual(result['counts']['contacted'], 1)
        self.assertEqual(result['counts']['converted'], 1)
        self.assertEqual(result['counts']['closed'], 0)
        self.assertEqual(result['total'], 4)

    def test_conversion_rate_calculated(self):
        from core.reports import get_inquiry_funnel
        from datetime import date
        self._make_inquiry('converted')
        self._make_inquiry('new')
        self._make_inquiry('new')
        self._make_inquiry('new')
        result = get_inquiry_funnel(date.today(), date.today())
        # 1 converted out of 4 total = 25%
        self.assertEqual(result['conversion_rate'], Decimal('25'))

    def test_date_range_filters_correctly(self):
        from core.reports import get_inquiry_funnel
        from datetime import date, timedelta
        self._make_inquiry('new', days_ago=0)   # today
        self._make_inquiry('new', days_ago=10)  # old, should be excluded
        today = date.today()
        result = get_inquiry_funnel(today, today)
        self.assertEqual(result['total'], 1)

    def test_dashboard_stats_includes_open_inquiries(self):
        from core.reports import get_dashboard_stats
        from website.models import Inquiry
        Inquiry.objects.create(
            name='Test', phone='0917',
            service_interested=Inquiry.ServiceInterested.RENTAL,
            message='test',
            status=Inquiry.Status.NEW,
        )
        Inquiry.objects.create(
            name='Test2', phone='0918',
            service_interested=Inquiry.ServiceInterested.RENTAL,
            message='test2',
            status=Inquiry.Status.CONTACTED,  # should NOT count
        )
        stats = get_dashboard_stats(date.today())
        self.assertIn('open_inquiries', stats)
        self.assertEqual(stats['open_inquiries'], 1)
