from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from core.models import TimeStampedModel, Customer, Transaction


class TentType(TimeStampedModel):
    name               = models.CharField(max_length=200)
    description        = models.TextField(blank=True)
    total_units        = models.PositiveSmallIntegerField()
    default_daily_rate = models.DecimalField(max_digits=10, decimal_places=2)
    default_deposit    = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.name

    def available_units(self, date_out, date_due):
        """Return units of this tent type not booked in [date_out, date_due).

        Overlap: existing.date_out < date_due AND existing.date_due > date_out.
        Counts only reserved/out/overdue orders.
        RentalLineItem and RentalOrder are defined later in this module;
        they resolve at call time — no circular import.
        """
        booked = (
            RentalLineItem.objects
            .filter(
                tent_type=self,
                order__date_out__lt=date_due,
                order__date_due__gt=date_out,
                order__status__in=[
                    RentalOrder.Status.RESERVED,
                    RentalOrder.Status.OUT,
                    RentalOrder.Status.OVERDUE,
                ],
            )
            .aggregate(total=Sum('quantity'))['total'] or 0
        )
        return self.total_units - booked


class RentalOrder(TimeStampedModel):
    class Status(models.TextChoices):
        RESERVED = 'reserved', 'Reserved'
        OUT      = 'out',      'Out'
        RETURNED = 'returned', 'Returned'
        CLOSED   = 'closed',   'Closed'
        OVERDUE  = 'overdue',  'Overdue'

    transaction    = models.OneToOneField(
        Transaction, on_delete=models.PROTECT, related_name='rental_order'
    )
    customer       = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name='rental_orders'
    )
    date_out       = models.DateField()
    date_due       = models.DateField()
    date_returned  = models.DateField(null=True, blank=True)
    status         = models.CharField(
        max_length=10, choices=Status.choices, default=Status.RESERVED
    )
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2)
    damage_fee     = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    @property
    def is_overdue(self):
        """True when date_due has passed and the order is still in an active status."""
        return (
            self.date_due < timezone.now().date()
            and self.status in (self.Status.RESERVED, self.Status.OUT, self.Status.OVERDUE)
        )

    def clean(self):
        if self.date_out and self.date_due and self.date_due < self.date_out:
            raise ValidationError({'date_due': 'Return date must be on or after the date out.'})

    def __str__(self):
        return f"RentalOrder #{self.pk} — {self.customer} ({self.get_status_display()})"


class RentalLineItem(TimeStampedModel):
    order      = models.ForeignKey(
        RentalOrder, on_delete=models.CASCADE, related_name='line_items'
    )
    tent_type  = models.ForeignKey(
        TentType, on_delete=models.PROTECT, related_name='rental_line_items'
    )
    quantity   = models.PositiveSmallIntegerField()
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2)
    days       = models.PositiveSmallIntegerField()
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    def save(self, *args, **kwargs):
        self.line_total = self.daily_rate * self.days * self.quantity
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity}x {self.tent_type} x {self.days}d @ ₱{self.daily_rate}/day"


class CustomTentSale(TimeStampedModel):
    class Status(models.TextChoices):
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED   = 'completed',   'Completed'
        HANDED_OVER = 'handed_over', 'Handed Over'

    transaction  = models.OneToOneField(
        Transaction, on_delete=models.PROTECT, related_name='custom_tent_sale'
    )
    customer     = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name='custom_tent_sales'
    )
    specs        = models.TextField()
    agreed_price = models.DecimalField(max_digits=10, decimal_places=2)
    status       = models.CharField(
        max_length=15, choices=Status.choices, default=Status.IN_PROGRESS
    )

    def __str__(self):
        return f"CustomSale #{self.pk} — {self.customer} ({self.get_status_display()})"
