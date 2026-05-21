from decimal import Decimal

from django.test import TestCase
from django.contrib.auth import get_user_model
from core.models import Customer, Transaction, Payment, Receipt, ActivityLog
from core.services import generate_receipt_number

User = get_user_model()


class UserModelTest(TestCase):
    def test_create_admin_user(self):
        user = User.objects.create_user(
            username='admin1', password='pass', role=User.Role.ADMIN
        )
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertFalse(user.is_available)

    def test_create_staff_user(self):
        user = User.objects.create_user(
            username='staff1', password='pass', role=User.Role.STAFF
        )
        self.assertEqual(user.role, User.Role.STAFF)

    def test_default_role_is_staff(self):
        user = User.objects.create_user(username='u', password='p')
        self.assertEqual(user.role, User.Role.STAFF)

    def test_is_available_defaults_false(self):
        user = User.objects.create_user(username='u2', password='p')
        self.assertFalse(user.is_available)

    def test_toggle_is_available(self):
        user = User.objects.create_user(username='u3', password='p')
        user.is_available = True
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_available)

    def test_create_customer_user(self):
        user = User.objects.create_user(
            username='cust1', password='pass', role=User.Role.CUSTOMER
        )
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_available)


class CustomerModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='cust', password='p', role=User.Role.CUSTOMER)

    def test_create_customer_minimum_fields(self):
        c = Customer.objects.create(name='Juan dela Cruz', phone='09171234567')
        self.assertEqual(str(c), 'Juan dela Cruz')

    def test_email_is_optional(self):
        c = Customer.objects.create(name='Maria', phone='0917')
        self.assertEqual(c.email, '')

    def test_account_is_nullable(self):
        c = Customer.objects.create(name='Walk-in', phone='0917')
        self.assertIsNone(c.account)

    def test_link_to_user_account(self):
        c = Customer.objects.create(name='Juan', phone='0917', account=self.user)
        self.assertEqual(c.account, self.user)
        self.assertEqual(self.user.customer_profile, c)

    def test_has_timestamps(self):
        c = Customer.objects.create(name='Juan', phone='0917')
        self.assertIsNotNone(c.created_at)
        self.assertIsNotNone(c.updated_at)

    def test_user_deletion_nullifies_account_not_customer(self):
        """Deleting the linked User sets account=None; Customer row survives."""
        c = Customer.objects.create(name='Juan', phone='0917', account=self.user)
        self.user.delete()
        c.refresh_from_db()
        self.assertIsNone(c.account)
        # Customer row still exists — not cascade-deleted
        self.assertTrue(Customer.objects.filter(pk=c.pk).exists())


class TransactionModelTest(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='staff2', password='p', role=User.Role.STAFF)
        self.customer = Customer.objects.create(name='Juan', phone='0917')

    def test_create_transaction(self):
        t = Transaction.objects.create(
            customer=self.customer,
            staff=self.staff,
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('500.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('500.00'),
        )
        self.assertEqual(t.status, Transaction.Status.OPEN)
        self.assertEqual(t.total, Decimal('500.00'))

    def test_subtotal_is_decimal(self):
        t = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('123.45'),
            tax_amount=Decimal('0.00'),
            total=Decimal('123.45'),
        )
        self.assertIsInstance(t.subtotal, Decimal)

    def test_no_hard_delete_on_void(self):
        """Voiding changes status; does not delete the row."""
        t = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )
        t.status = Transaction.Status.VOID
        t.save()
        self.assertTrue(Transaction.objects.filter(pk=t.pk).exists())
        self.assertEqual(Transaction.objects.get(pk=t.pk).status, 'void')

    def test_hard_delete_is_forbidden(self):
        """Transaction.delete() must raise PermissionDenied — use VOID instead."""
        from django.core.exceptions import PermissionDenied
        t = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )
        with self.assertRaises(PermissionDenied):
            t.delete()
        # Row still exists
        self.assertTrue(Transaction.objects.filter(pk=t.pk).exists())

    def test_clean_validates_total_equals_subtotal_plus_tax(self):
        """clean() raises ValidationError if total != subtotal + tax_amount."""
        from django.core.exceptions import ValidationError
        t = Transaction(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('999.00'),  # wrong total
        )
        with self.assertRaises(ValidationError):
            t.clean()

    def test_customer_is_optional(self):
        """Walk-in transaction with no customer record."""
        t = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('50.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('50.00'),
        )
        self.assertIsNone(t.customer)

    def test_str(self):
        t = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )
        self.assertIn('Rental', str(t))  # capital R — uses get_business_display()


class PaymentModelTest(TestCase):
    def setUp(self):
        self.txn = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('1000.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('1000.00'),
        )

    def test_create_payment(self):
        p = Payment.objects.create(
            transaction=self.txn,
            amount=Decimal('500.00'),
            method=Payment.Method.CASH,
            kind=Payment.Kind.PAYMENT,
        )
        self.assertEqual(p.amount, Decimal('500.00'))
        self.assertIsNotNone(p.paid_at)

    def test_deposit_kind(self):
        p = Payment.objects.create(
            transaction=self.txn,
            amount=Decimal('200.00'),
            kind=Payment.Kind.DEPOSIT,
        )
        self.assertEqual(p.kind, Payment.Kind.DEPOSIT)

    def test_refund_kind(self):
        p = Payment.objects.create(
            transaction=self.txn,
            amount=Decimal('200.00'),
            kind=Payment.Kind.REFUND,
        )
        self.assertEqual(p.kind, Payment.Kind.REFUND)

    def test_amount_is_decimal(self):
        p = Payment.objects.create(
            transaction=self.txn, amount=Decimal('99.99')
        )
        self.assertIsInstance(p.amount, Decimal)

    def test_str(self):
        p = Payment.objects.create(
            transaction=self.txn, amount=Decimal('100.00'), kind=Payment.Kind.DOWNPAYMENT
        )
        self.assertIn('100.00', str(p))

    def test_gcash_method(self):
        p = Payment.objects.create(
            transaction=self.txn, amount=Decimal('500.00'), method=Payment.Method.GCASH
        )
        self.assertEqual(p.method, Payment.Method.GCASH)


class ReceiptModelTest(TestCase):
    def setUp(self):
        self.txn = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )

    def test_receipt_number_format(self):
        num = generate_receipt_number()
        import re
        self.assertRegex(num, r'^\d{4}-\d{6}$')  # e.g. 2026-000001

    def test_receipt_number_increments(self):
        n1 = generate_receipt_number()
        Receipt.objects.create(transaction=self.txn, receipt_number=n1)
        txn2 = Transaction.objects.create(
            business=Transaction.Business.RENTAL,
            subtotal=Decimal('50.00'), tax_amount=Decimal('0.00'), total=Decimal('50.00')
        )
        n2 = generate_receipt_number()
        self.assertNotEqual(n1, n2)

    def test_receipt_number_unique(self):
        Receipt.objects.create(transaction=self.txn, receipt_number='2026-000001')
        with self.assertRaises(Exception):
            txn2 = Transaction.objects.create(
                business=Transaction.Business.RENTAL,
                subtotal=Decimal('50.00'), tax_amount=Decimal('0.00'), total=Decimal('50.00')
            )
            Receipt.objects.create(transaction=txn2, receipt_number='2026-000001')

    def test_emailed_defaults_false(self):
        r = Receipt.objects.create(transaction=self.txn, receipt_number='2026-000002')
        self.assertFalse(r.emailed)

    def test_str_is_receipt_number(self):
        r = Receipt.objects.create(transaction=self.txn, receipt_number='2026-000003')
        self.assertEqual(str(r), '2026-000003')

    def test_has_timestamps(self):
        r = Receipt.objects.create(transaction=self.txn, receipt_number='2026-000010')
        self.assertIsNotNone(r.created_at)
        self.assertIsNotNone(r.updated_at)

    def test_one_receipt_per_transaction(self):
        """Receipt has OneToOne with Transaction — second receipt for same txn raises."""
        Receipt.objects.create(transaction=self.txn, receipt_number='2026-000004')
        with self.assertRaises(Exception):
            Receipt.objects.create(transaction=self.txn, receipt_number='2026-000005')


class ActivityLogModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='logger', password='p')

    def test_create_log_entry(self):
        log = ActivityLog.objects.create(
            user=self.user,
            action='void_transaction',
            target_type='Transaction',
            target_id=42,
            detail='Voided by admin',
        )
        self.assertEqual(log.action, 'void_transaction')
        self.assertIsNotNone(log.timestamp)

    def test_log_has_no_updated_at(self):
        """ActivityLog is immutable — no updated_at field."""
        self.assertFalse(hasattr(ActivityLog, 'updated_at'))

    def test_ordering_newest_first(self):
        ActivityLog.objects.create(user=self.user, action='first')
        ActivityLog.objects.create(user=self.user, action='second')
        logs = list(ActivityLog.objects.values_list('action', flat=True))
        self.assertEqual(logs[0], 'second')

    def test_user_nullable(self):
        """System-generated logs may have no user."""
        log = ActivityLog.objects.create(action='system_event')
        self.assertIsNone(log.user)

    def test_str_format(self):
        log = ActivityLog.objects.create(user=self.user, action='test_action')
        self.assertIn('test_action', str(log))

    def test_all_optional_fields_blank(self):
        """Only action is required; all other fields are optional."""
        log = ActivityLog.objects.create(action='minimal')
        self.assertEqual(log.target_type, '')
        self.assertIsNone(log.target_id)
        self.assertEqual(log.detail, '')

    def test_user_set_null_on_delete(self):
        """When the referenced user is deleted, log entry is preserved with user=NULL."""
        temp_user = User.objects.create_user(username='temp', password='p')
        log = ActivityLog.objects.create(user=temp_user, action='did_something')
        temp_user.delete()
        log.refresh_from_db()
        self.assertIsNone(log.user)
        self.assertEqual(log.action, 'did_something')
