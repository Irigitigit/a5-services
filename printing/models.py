from django.db import models
from django.core.validators import MinValueValidator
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
    color_mode = models.CharField(max_length=20, choices=ColorMode.choices, blank=True, null=True)
    sided      = models.CharField(max_length=20, choices=Sided.choices, blank=True, null=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active  = models.BooleanField(default=True)

    class Meta:
        ordering = ['label']

    def __str__(self):
        return self.label

    def get_unit_price(self, quantity):
        """Return unit price for a given quantity, applying the best matching tier if any.

        PricingTier is defined later in this module; resolves at call time — no circular import.
        """
        tier = (
            PricingTier.objects
            .filter(variant=self, min_qty__lte=quantity)
            .order_by('-min_qty')
            .first()
        )
        return tier.unit_price if tier else self.unit_price


class PricingTier(models.Model):
    variant    = models.ForeignKey(
        ServiceVariant, on_delete=models.CASCADE, related_name='pricing_tiers'
    )
    min_qty    = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ['min_qty']
        constraints = [
            models.UniqueConstraint(fields=['variant', 'min_qty'], name='unique_pricingtier_variant_qty')
        ]

    def __str__(self):
        return f"{self.variant.label} ≥{self.min_qty} → ₱{self.unit_price}"


class PrintJob(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING     = 'pending',     'Pending'
        IN_PROGRESS = 'in_progress', 'In Progress'
        READY       = 'ready',       'Ready'
        RELEASED    = 'released',    'Released'

    transaction = models.OneToOneField(
        Transaction, on_delete=models.PROTECT, related_name='print_job'
    )
    customer    = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name='print_jobs'
    )
    status      = models.CharField(
        max_length=15, choices=Status.choices, default=Status.PENDING
    )
    notes       = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"PrintJob #{self.pk} — {self.customer} ({self.get_status_display()})"


class PrintJobItem(TimeStampedModel):
    job        = models.ForeignKey(PrintJob, on_delete=models.CASCADE, related_name='items')
    variant    = models.ForeignKey(
        ServiceVariant, on_delete=models.PROTECT, related_name='print_job_items'
    )
    quantity   = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ['id']

    def save(self, *args, **kwargs):
        self.line_total = self.unit_price * self.quantity
        if 'update_fields' in kwargs and 'line_total' not in kwargs['update_fields']:
            kwargs['update_fields'] = list(kwargs['update_fields']) + ['line_total']
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity}x {self.variant} @ ₱{self.unit_price}"


class PrintFile(models.Model):
    job           = models.ForeignKey(PrintJob, on_delete=models.CASCADE, related_name='files')
    file          = models.FileField(upload_to='print_files/')
    original_name = models.CharField(max_length=255)
    uploaded_at   = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name
