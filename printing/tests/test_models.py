from django.test import TestCase
from printing.models import Service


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
