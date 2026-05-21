from django.db import models
from core.models import TimeStampedModel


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


class ServiceVariant(TimeStampedModel):
    class ColorMode(models.TextChoices):
        COLOR = 'color', 'Color'
        BW    = 'bw',    'Black & White'

    class Sided(models.TextChoices):
        SINGLE = 'single', 'Single-sided'
        DOUBLE = 'double', 'Double-sided'

    service    = models.ForeignKey(Service, on_delete=models.PROTECT, related_name='variants')
    label      = models.CharField(max_length=200)
    size       = models.CharField(max_length=20, blank=True, null=True)
    color_mode = models.CharField(max_length=5, choices=ColorMode.choices, blank=True, null=True)
    sided      = models.CharField(max_length=6, choices=Sided.choices, blank=True, null=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active  = models.BooleanField(default=True)

    def __str__(self):
        return self.label

    def get_unit_price(self, quantity):
        """Return unit price for a given quantity, applying the best matching tier if any.

        PricingTier is defined later in this module; resolves at call time — no circular import.
        Falls back to base unit_price when PricingTier has not yet been defined (Tasks 1-2).
        """
        try:
            tier = (
                PricingTier.objects
                .filter(variant=self, min_qty__lte=quantity)
                .order_by('-min_qty')
                .first()
            )
        except NameError:
            tier = None
        return tier.unit_price if tier else self.unit_price


# PricingTier, PrintJob, PrintJobItem, PrintFile added in Tasks 3-6.
