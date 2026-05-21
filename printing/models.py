from django.db import models
from core.models import TimeStampedModel, Customer, Transaction


class Service(TimeStampedModel):
    class Category(models.TextChoices):
        PAPER_PRINTING = 'paper_printing', 'Paper Printing'
        PHOTOCOPY      = 'photocopy',      'Photocopy/Xerox'
        ID_PRINTING    = 'id_printing',    'ID Printing'
        LANYARD        = 'lanyard',        'Lanyard'
        SHIRT_PRINTING = 'shirt_printing', 'Shirt Printing'
        MUG_PRINTING   = 'mug_printing',   'Mug Printing'
        STICKER        = 'sticker',        'Sticker Printing'

    class Unit(models.TextChoices):
        PER_PAGE  = 'per_page',  'Per Page'
        PER_PIECE = 'per_piece', 'Per Piece'
        PER_SHEET = 'per_sheet', 'Per Sheet'

    name      = models.CharField(max_length=200)
    category  = models.CharField(max_length=20, choices=Category.choices)
    unit      = models.CharField(max_length=10, choices=Unit.choices)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


# ServiceVariant, PricingTier, PrintJob, PrintJobItem, PrintFile added in Tasks 2-6.
