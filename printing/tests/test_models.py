from decimal import Decimal
from django.test import TestCase
from printing.models import Service, ServiceVariant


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
