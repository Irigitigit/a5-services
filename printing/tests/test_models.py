from decimal import Decimal
from django.test import TestCase
from core.models import Customer, Transaction
from printing.models import Service, ServiceVariant, PricingTier, PrintJob, PrintJobItem, PrintFile


class ServiceModelTest(TestCase):
    def test_create_service(self):
        svc = Service.objects.create(
            name='Paper Printing',
            category=Service.Category.PAPER_PRINTING,
            unit=Service.Unit.PER_PAGE,
        )
        self.assertTrue(svc.is_active)
        self.assertIsNotNone(svc.created_at)
        self.assertIsNotNone(svc.updated_at)

    def test_str_is_name(self):
        svc = Service.objects.create(
            name='Mug Printing',
            category=Service.Category.MUG_PRINTING,
            unit=Service.Unit.PER_PIECE,
        )
        self.assertEqual(str(svc), 'Mug Printing')

    def test_all_category_choices(self):
        choices = [c.value for c in Service.Category]
        for expected in ('paper_printing', 'photocopy', 'id_printing', 'lanyard',
                         'shirt_printing', 'mug_printing', 'sticker'):
            self.assertIn(expected, choices)

    def test_all_unit_choices(self):
        choices = [c.value for c in Service.Unit]
        for expected in ('per_page', 'per_piece', 'per_sheet'):
            self.assertIn(expected, choices)


class ServiceVariantModelTest(TestCase):
    def setUp(self):
        self.service = Service.objects.create(
            name='Paper Printing',
            category=Service.Category.PAPER_PRINTING,
            unit=Service.Unit.PER_PAGE,
        )

    def test_create_variant(self):
        variant = ServiceVariant.objects.create(
            service=self.service,
            label='A4 - Color - Single',
            size='A4',
            color_mode=ServiceVariant.ColorMode.COLOR,
            sided=ServiceVariant.Sided.SINGLE,
            unit_price=Decimal('5.00'),
        )
        self.assertTrue(variant.is_active)
        self.assertIsNotNone(variant.created_at)
        self.assertIsNotNone(variant.updated_at)

    def test_str_is_label(self):
        variant = ServiceVariant.objects.create(
            service=self.service,
            label='A4 - B&W',
            unit_price=Decimal('3.00'),
        )
        self.assertEqual(str(variant), 'A4 - B&W')

    def test_nullable_attributes(self):
        variant = ServiceVariant.objects.create(
            service=self.service,
            label='Custom Variant',
            unit_price=Decimal('10.00'),
        )
        self.assertIsNone(variant.size)
        self.assertIsNone(variant.color_mode)
        self.assertIsNone(variant.sided)

    def test_unit_price_is_decimal(self):
        variant = ServiceVariant.objects.create(
            service=self.service,
            label='Test',
            unit_price=Decimal('7.50'),
        )
        self.assertIsInstance(variant.unit_price, Decimal)

    def test_get_unit_price_without_tiers_returns_base(self):
        variant = ServiceVariant.objects.create(
            service=self.service,
            label='A4 - Color',
            unit_price=Decimal('5.00'),
        )
        self.assertEqual(variant.get_unit_price(1), Decimal('5.00'))
        self.assertEqual(variant.get_unit_price(100), Decimal('5.00'))


class PricingTierModelTest(TestCase):
    def setUp(self):
        self.service = Service.objects.create(
            name='Sticker Printing',
            category=Service.Category.STICKER,
            unit=Service.Unit.PER_SHEET,
        )
        self.variant = ServiceVariant.objects.create(
            service=self.service,
            label='Sticker Sheet',
            unit_price=Decimal('20.00'),
        )

    def test_create_pricing_tier(self):
        tier = PricingTier.objects.create(
            variant=self.variant,
            min_qty=10,
            unit_price=Decimal('15.00'),
        )
        self.assertEqual(tier.min_qty, 10)
        self.assertEqual(tier.unit_price, Decimal('15.00'))

    def test_get_unit_price_applies_best_tier(self):
        PricingTier.objects.create(variant=self.variant, min_qty=10, unit_price=Decimal('15.00'))
        PricingTier.objects.create(variant=self.variant, min_qty=50, unit_price=Decimal('10.00'))
        # below first tier threshold — base price
        self.assertEqual(self.variant.get_unit_price(5), Decimal('20.00'))
        # exactly at first tier threshold
        self.assertEqual(self.variant.get_unit_price(10), Decimal('15.00'))
        # exactly at second tier threshold
        self.assertEqual(self.variant.get_unit_price(50), Decimal('10.00'))
        # above second tier — still second tier price
        self.assertEqual(self.variant.get_unit_price(100), Decimal('10.00'))

    def test_get_unit_price_no_tier_below_min(self):
        PricingTier.objects.create(variant=self.variant, min_qty=20, unit_price=Decimal('12.00'))
        # quantity below tier threshold — returns base price
        self.assertEqual(self.variant.get_unit_price(5), Decimal('20.00'))

    def test_unit_price_is_decimal(self):
        tier = PricingTier.objects.create(
            variant=self.variant,
            min_qty=5,
            unit_price=Decimal('18.00'),
        )
        self.assertIsInstance(tier.unit_price, Decimal)

    def test_str_contains_label_and_qty(self):
        tier = PricingTier.objects.create(
            variant=self.variant,
            min_qty=10,
            unit_price=Decimal('15.00'),
        )
        s = str(tier)
        self.assertIn('Sticker Sheet', s)
        self.assertIn('10', s)


class PrintJobModelTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name='Juan dela Cruz', phone='09171234567')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('500.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('500.00'),
        )

    def test_create_print_job(self):
        job = PrintJob.objects.create(
            transaction=self.txn,
            customer=self.customer,
        )
        self.assertEqual(job.status, PrintJob.Status.PENDING)
        self.assertEqual(job.notes, '')
        self.assertIsNotNone(job.created_at)
        self.assertIsNotNone(job.updated_at)

    def test_str_includes_customer_and_status(self):
        job = PrintJob.objects.create(
            transaction=self.txn,
            customer=self.customer,
        )
        self.assertIn('Juan', str(job))
        self.assertIn('Pending', str(job))

    def test_all_status_choices(self):
        choices = [c.value for c in PrintJob.Status]
        for expected in ('pending', 'in_progress', 'ready', 'released'):
            self.assertIn(expected, choices)

    def test_notes_optional(self):
        job = PrintJob.objects.create(
            transaction=self.txn,
            customer=self.customer,
            notes='Rush order',
        )
        self.assertEqual(job.notes, 'Rush order')

    def test_transaction_is_unique_per_job(self):
        """Two PrintJobs cannot share the same Transaction (OneToOne constraint)."""
        from django.db import IntegrityError
        PrintJob.objects.create(
            transaction=self.txn,
            customer=self.customer,
        )
        with self.assertRaises(IntegrityError):
            PrintJob.objects.create(
                transaction=self.txn,
                customer=self.customer,
            )


class PrintJobItemModelTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name='Maria Santos', phone='09172222222')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('300.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('300.00'),
        )
        self.service = Service.objects.create(
            name='Paper Printing',
            category=Service.Category.PAPER_PRINTING,
            unit=Service.Unit.PER_PAGE,
        )
        self.variant = ServiceVariant.objects.create(
            service=self.service,
            label='A4 - Color',
            unit_price=Decimal('5.00'),
        )
        self.job = PrintJob.objects.create(
            transaction=self.txn,
            customer=self.customer,
        )

    def test_create_line_item(self):
        item = PrintJobItem.objects.create(
            job=self.job,
            variant=self.variant,
            quantity=10,
            unit_price=Decimal('5.00'),
            line_total=Decimal('0.00'),  # overwritten by save()
        )
        self.assertEqual(item.line_total, Decimal('50.00'))  # 5 * 10
        self.assertIsNotNone(item.created_at)

    def test_line_total_auto_computed_on_save(self):
        item = PrintJobItem.objects.create(
            job=self.job,
            variant=self.variant,
            quantity=3,
            unit_price=Decimal('7.00'),
            line_total=Decimal('0.00'),
        )
        self.assertEqual(item.line_total, Decimal('21.00'))  # 7 * 3

    def test_unit_price_is_snapshotted(self):
        """Changing variant.unit_price does not retroactively change line items."""
        item = PrintJobItem.objects.create(
            job=self.job,
            variant=self.variant,
            quantity=1,
            unit_price=Decimal('5.00'),
            line_total=Decimal('0.00'),
        )
        self.variant.unit_price = Decimal('99.00')
        self.variant.save()
        item.refresh_from_db()
        self.assertEqual(item.unit_price, Decimal('5.00'))

    def test_str_contains_variant_label(self):
        item = PrintJobItem.objects.create(
            job=self.job,
            variant=self.variant,
            quantity=2,
            unit_price=Decimal('5.00'),
            line_total=Decimal('0.00'),
        )
        self.assertIn('A4 - Color', str(item))

    def test_has_timestamps(self):
        item = PrintJobItem.objects.create(
            job=self.job,
            variant=self.variant,
            quantity=1,
            unit_price=Decimal('5.00'),
            line_total=Decimal('0.00'),
        )
        self.assertIsNotNone(item.created_at)
        self.assertIsNotNone(item.updated_at)

    def test_quantity_must_be_at_least_one(self):
        from django.core.exceptions import ValidationError
        item = PrintJobItem(
            job=self.job,
            variant=self.variant,
            quantity=0,
            unit_price=Decimal('5.00'),
            line_total=Decimal('0.00'),
        )
        with self.assertRaises(ValidationError):
            item.full_clean()


class PrintFileModelTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name='Pedro Cruz', phone='09173333333')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )
        self.job = PrintJob.objects.create(
            transaction=self.txn,
            customer=self.customer,
        )

    def test_create_print_file(self):
        pf = PrintFile.objects.create(
            job=self.job,
            file='print_files/test.pdf',
            original_name='test.pdf',
        )
        self.assertIsNotNone(pf.uploaded_at)
        # PrintFile has no created_at — only uploaded_at
        self.assertFalse(hasattr(pf, 'created_at'))

    def test_str_is_original_name(self):
        pf = PrintFile.objects.create(
            job=self.job,
            file='print_files/brochure.pdf',
            original_name='brochure.pdf',
        )
        self.assertEqual(str(pf), 'brochure.pdf')
