from decimal import Decimal
from datetime import date, timedelta
from django.test import TestCase
from django.utils import timezone
from core.models import Customer, Transaction
from rentals.models import TentType, RentalOrder


class TentTypeModelTest(TestCase):
    def test_create_tent_type(self):
        tt = TentType.objects.create(
            name='Standard Tent',
            total_units=5,
            default_daily_rate=Decimal('500.00'),
            default_deposit=Decimal('1000.00'),
        )
        self.assertEqual(str(tt), 'Standard Tent')
        self.assertIsNotNone(tt.created_at)
        self.assertIsNotNone(tt.updated_at)

    def test_description_is_optional(self):
        tt = TentType.objects.create(
            name='Basic Tent', total_units=2,
            default_daily_rate=Decimal('300.00'),
            default_deposit=Decimal('600.00'),
        )
        self.assertEqual(tt.description, '')

    def test_decimal_fields(self):
        tt = TentType.objects.create(
            name='Premium', total_units=1,
            default_daily_rate=Decimal('999.99'),
            default_deposit=Decimal('2000.00'),
        )
        self.assertIsInstance(tt.default_daily_rate, Decimal)
        self.assertIsInstance(tt.default_deposit, Decimal)

    def test_str_is_name(self):
        tt = TentType.objects.create(
            name='Wedding Tent', total_units=3,
            default_daily_rate=Decimal('1500.00'),
            default_deposit=Decimal('3000.00'),
        )
        self.assertEqual(str(tt), 'Wedding Tent')


class RentalOrderModelTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name='Juan dela Cruz', phone='09171234567')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('2000.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('2000.00'),
        )

    def test_create_rental_order(self):
        order = RentalOrder.objects.create(
            transaction=self.txn,
            customer=self.customer,
            date_out=date(2026, 6, 1),
            date_due=date(2026, 6, 5),
            deposit_amount=Decimal('1000.00'),
        )
        self.assertEqual(order.status, RentalOrder.Status.RESERVED)
        self.assertIsNone(order.date_returned)
        self.assertIsNone(order.damage_fee)
        self.assertIsNotNone(order.created_at)

    def test_str_includes_customer_and_status(self):
        order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=date(2026, 6, 1), date_due=date(2026, 6, 5),
            deposit_amount=Decimal('1000.00'),
        )
        self.assertIn('Juan', str(order))
        self.assertIn('Reserved', str(order))

    def test_is_overdue_when_past_due_and_active(self):
        yesterday = timezone.now().date() - timedelta(days=1)
        order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=yesterday - timedelta(days=3),
            date_due=yesterday,
            deposit_amount=Decimal('1000.00'),
            status=RentalOrder.Status.OUT,
        )
        self.assertTrue(order.is_overdue)

    def test_is_overdue_false_when_returned(self):
        yesterday = timezone.now().date() - timedelta(days=1)
        order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=yesterday - timedelta(days=3),
            date_due=yesterday,
            deposit_amount=Decimal('1000.00'),
            status=RentalOrder.Status.RETURNED,
        )
        self.assertFalse(order.is_overdue)

    def test_is_overdue_false_when_not_past_due(self):
        tomorrow = timezone.now().date() + timedelta(days=1)
        order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=timezone.now().date(),
            date_due=tomorrow,
            deposit_amount=Decimal('1000.00'),
            status=RentalOrder.Status.OUT,
        )
        self.assertFalse(order.is_overdue)

    def test_clean_rejects_date_due_before_date_out(self):
        from django.core.exceptions import ValidationError
        order = RentalOrder(
            transaction=self.txn, customer=self.customer,
            date_out=date(2026, 6, 10),
            date_due=date(2026, 6, 5),
            deposit_amount=Decimal('1000.00'),
        )
        with self.assertRaises(ValidationError):
            order.clean()

    def test_deposit_amount_is_decimal(self):
        order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=date(2026, 6, 1), date_due=date(2026, 6, 5),
            deposit_amount=Decimal('500.00'),
        )
        self.assertIsInstance(order.deposit_amount, Decimal)

    def test_all_status_choices(self):
        choices = [c.value for c in RentalOrder.Status]
        for expected in ('reserved', 'out', 'returned', 'closed', 'overdue'):
            self.assertIn(expected, choices)

    def test_is_overdue_true_when_status_is_overdue(self):
        yesterday = timezone.now().date() - timedelta(days=1)
        order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=yesterday - timedelta(days=3),
            date_due=yesterday,
            deposit_amount=Decimal('1000.00'),
            status=RentalOrder.Status.OVERDUE,
        )
        self.assertTrue(order.is_overdue)

    def test_clean_allows_same_day_rental(self):
        order = RentalOrder(
            transaction=self.txn, customer=self.customer,
            date_out=date(2026, 6, 1), date_due=date(2026, 6, 1),
            deposit_amount=Decimal('1000.00'),
        )
        order.clean()  # should not raise
