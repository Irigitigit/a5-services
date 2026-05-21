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


# RentalOrder, RentalLineItem, and CustomTentSale will be added in Tasks 2-4.
# TentType.available_units() references them — safe because they resolve at call time.
