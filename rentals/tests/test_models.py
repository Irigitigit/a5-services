from decimal import Decimal
from datetime import date, timedelta
from django.test import TestCase
from django.utils import timezone
from core.models import Customer, Transaction
from rentals.models import TentType, RentalOrder, RentalLineItem, CustomTentSale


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


class RentalLineItemModelTest(TestCase):
    def setUp(self):
        self.tent_type = TentType.objects.create(
            name='Standard Tent', total_units=5,
            default_daily_rate=Decimal('500.00'),
            default_deposit=Decimal('1000.00'),
        )
        self.customer = Customer.objects.create(name='Maria Santos', phone='09171111111')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('2000.00'), tax_amount=Decimal('0.00'), total=Decimal('2000.00'),
        )
        self.order = RentalOrder.objects.create(
            transaction=self.txn, customer=self.customer,
            date_out=date(2026, 6, 1), date_due=date(2026, 6, 5),
            deposit_amount=Decimal('1000.00'),
        )

    def test_create_line_item(self):
        item = RentalLineItem.objects.create(
            order=self.order, tent_type=self.tent_type,
            quantity=2, daily_rate=Decimal('500.00'), days=4,
            line_total=Decimal('0.00'),  # overwritten by save()
        )
        self.assertEqual(item.line_total, Decimal('4000.00'))  # 500 * 4 * 2
        self.assertIsNotNone(item.created_at)

    def test_line_total_auto_computed_on_save(self):
        item = RentalLineItem.objects.create(
            order=self.order, tent_type=self.tent_type,
            quantity=3, daily_rate=Decimal('600.00'), days=2,
            line_total=Decimal('0.00'),
        )
        self.assertEqual(item.line_total, Decimal('3600.00'))  # 600 * 2 * 3

    def test_daily_rate_is_snapshotted(self):
        """Changing TentType.default_daily_rate does not retroactively change line items."""
        item = RentalLineItem.objects.create(
            order=self.order, tent_type=self.tent_type,
            quantity=1, daily_rate=Decimal('500.00'), days=3,
            line_total=Decimal('0.00'),
        )
        self.tent_type.default_daily_rate = Decimal('999.00')
        self.tent_type.save()
        item.refresh_from_db()
        self.assertEqual(item.daily_rate, Decimal('500.00'))  # unchanged

    def test_str_contains_tent_name_and_quantity(self):
        item = RentalLineItem.objects.create(
            order=self.order, tent_type=self.tent_type,
            quantity=2, daily_rate=Decimal('500.00'), days=4,
            line_total=Decimal('0.00'),
        )
        self.assertIn('Standard Tent', str(item))
        self.assertIn('2', str(item))

    def test_has_timestamps(self):
        item = RentalLineItem.objects.create(
            order=self.order, tent_type=self.tent_type,
            quantity=1, daily_rate=Decimal('500.00'), days=1,
            line_total=Decimal('0.00'),
        )
        self.assertIsNotNone(item.created_at)
        self.assertIsNotNone(item.updated_at)


class TentTypeAvailabilityTest(TestCase):
    """Tests for TentType.available_units() — requires RentalLineItem table to exist."""

    def setUp(self):
        self.tent_type = TentType.objects.create(
            name='Availability Tent', total_units=5,
            default_daily_rate=Decimal('500.00'),
            default_deposit=Decimal('1000.00'),
        )
        self.customer = Customer.objects.create(name='Pedro Cruz', phone='09172222222')

    def _make_order(self, date_out, date_due, quantity, status='reserved'):
        """Helper: create a Transaction + RentalOrder + RentalLineItem."""
        txn = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('1000.00'), tax_amount=Decimal('0.00'), total=Decimal('1000.00'),
        )
        order = RentalOrder.objects.create(
            transaction=txn, customer=self.customer,
            date_out=date_out, date_due=date_due,
            deposit_amount=Decimal('500.00'), status=status,
        )
        RentalLineItem.objects.create(
            order=order, tent_type=self.tent_type,
            quantity=quantity,
            daily_rate=Decimal('500.00'),
            days=(date_due - date_out).days,
            line_total=Decimal('0.00'),
        )
        return order

    def test_all_available_when_no_bookings(self):
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 1), date(2026, 6, 5)), 5)

    def test_available_reduced_by_overlapping_booking(self):
        self._make_order(date(2026, 6, 1), date(2026, 6, 10), quantity=3)
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 5), date(2026, 6, 8)), 2)

    def test_non_overlapping_booking_does_not_reduce(self):
        # Existing ends June 5; new starts June 5. date_due=June5 NOT > date_out=June5.
        self._make_order(date(2026, 6, 1), date(2026, 6, 5), quantity=3)
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 5), date(2026, 6, 10)), 5)

    def test_returned_order_does_not_reduce_availability(self):
        self._make_order(date(2026, 6, 1), date(2026, 6, 10), quantity=3, status='returned')
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 5), date(2026, 6, 8)), 5)

    def test_closed_order_does_not_reduce_availability(self):
        self._make_order(date(2026, 6, 1), date(2026, 6, 10), quantity=3, status='closed')
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 5), date(2026, 6, 8)), 5)

    def test_overdue_order_still_reduces_availability(self):
        self._make_order(date(2026, 6, 1), date(2026, 6, 10), quantity=2, status='overdue')
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 5), date(2026, 6, 8)), 3)

    def test_fully_booked_returns_zero(self):
        self._make_order(date(2026, 6, 1), date(2026, 6, 10), quantity=5)
        self.assertEqual(self.tent_type.available_units(date(2026, 6, 5), date(2026, 6, 8)), 0)


class CustomTentSaleModelTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name='Ana Reyes', phone='09173333333')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('15000.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('15000.00'),
        )

    def test_create_custom_sale(self):
        sale = CustomTentSale.objects.create(
            transaction=self.txn,
            customer=self.customer,
            specs='10x10m white wedding tent, custom logo embroidery',
            agreed_price=Decimal('15000.00'),
        )
        self.assertEqual(sale.status, CustomTentSale.Status.IN_PROGRESS)
        self.assertIsNotNone(sale.created_at)

    def test_str_includes_customer_and_status(self):
        sale = CustomTentSale.objects.create(
            transaction=self.txn, customer=self.customer,
            specs='Party tent', agreed_price=Decimal('8000.00'),
        )
        self.assertIn('Ana', str(sale))
        self.assertIn('In Progress', str(sale))

    def test_agreed_price_is_decimal(self):
        sale = CustomTentSale.objects.create(
            transaction=self.txn, customer=self.customer,
            specs='Small tent', agreed_price=Decimal('5000.00'),
        )
        self.assertIsInstance(sale.agreed_price, Decimal)

    def test_all_status_choices(self):
        choices = [c.value for c in CustomTentSale.Status]
        for expected in ('in_progress', 'completed', 'handed_over'):
            self.assertIn(expected, choices)

    def test_has_timestamps(self):
        sale = CustomTentSale.objects.create(
            transaction=self.txn, customer=self.customer,
            specs='Test tent', agreed_price=Decimal('1000.00'),
        )
        self.assertIsNotNone(sale.created_at)
        self.assertIsNotNone(sale.updated_at)
