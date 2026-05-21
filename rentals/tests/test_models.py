from decimal import Decimal
from datetime import date
from django.test import TestCase
from rentals.models import TentType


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
