from datetime import date


def generate_receipt_number():
    """Return next receipt number in YYYY-NNNNNN format (e.g. 2026-000001).

    Finds the highest existing receipt number for the current year and increments
    the sequence. Thread-safety note: for v1 single-process use this is sufficient;
    a production multi-process deploy should use SELECT FOR UPDATE or a DB sequence.
    """
    from .models import Receipt
    year = date.today().year
    prefix = f"{year}-"
    last = (
        Receipt.objects
        .filter(receipt_number__startswith=prefix)
        .order_by('-receipt_number')
        .values_list('receipt_number', flat=True)
        .first()
    )
    if last:
        seq = int(last.split('-')[1]) + 1
    else:
        seq = 1
    return f"{year}-{seq:06d}"
