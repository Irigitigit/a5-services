"""
Core service layer — receipt number generation, PDF generation, and email delivery for receipts.
"""
from datetime import date

from django.conf import settings
from django.template.loader import render_to_string
from django.core.mail import EmailMessage

try:
    import weasyprint
except (ImportError, OSError):
    weasyprint = None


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


def generate_receipt_pdf(receipt):
    """Render receipt_pdf.html through WeasyPrint and return raw PDF bytes."""
    context = {
        'receipt': receipt,
        'transaction': receipt.transaction,
        'customer': receipt.transaction.customer,
        'business_name': settings.BUSINESS_NAME,
        'business_address': settings.BUSINESS_ADDRESS,
        'business_phone': settings.BUSINESS_PHONE,
        'business_email': settings.BUSINESS_EMAIL,
        'rental_order': None,
        'line_items': [],
        'print_job': None,
        'print_items': [],
    }

    try:
        rental_order = receipt.transaction.rental_order
        context['rental_order'] = rental_order
        context['line_items'] = list(rental_order.line_items.select_related('tent_type'))
    except Exception:
        pass

    try:
        print_job = receipt.transaction.print_job
        context['print_job'] = print_job
        context['print_items'] = list(print_job.items.select_related('variant'))
    except Exception:
        pass

    html_string = render_to_string('core/receipt_pdf.html', context)
    pdf_bytes = weasyprint.HTML(string=html_string).write_pdf()
    return pdf_bytes


def send_receipt_email(receipt):
    """Generate receipt PDF and email it to the customer."""
    pdf_bytes = generate_receipt_pdf(receipt)
    email = EmailMessage(
        subject=f"Your receipt from {settings.BUSINESS_NAME} — {receipt.receipt_number}",
        body=(
            f"Dear {receipt.transaction.customer.name},\n\n"
            "Please find your receipt attached.\n\n"
            f"Thank you for choosing {settings.BUSINESS_NAME}!"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[receipt.transaction.customer.email],
    )
    email.attach(
        f"receipt-{receipt.receipt_number}.pdf",
        pdf_bytes,
        "application/pdf",
    )
    email.send(fail_silently=True)


# ── Order creation & payment helpers ─────────────────────────────────────────

from decimal import Decimal
from django.db import transaction as db_transaction


def get_or_create_customer(name, phone, email=''):
    """Find a Customer by phone number, or create one.

    Used by POS views so staff can quickly look up or register walk-in customers.
    """
    from .models import Customer
    customer = Customer.objects.filter(phone=phone).first()
    if customer is None:
        customer = Customer.objects.create(name=name, phone=phone, email=email or '')
    return customer


def create_rental_order(customer, staff, date_out, date_due, items_data, deposit_amount):
    """Atomically create Transaction + RentalOrder + RentalLineItems.

    items_data: list of dicts with keys tent_type, quantity, daily_rate, days.
    Returns (transaction, rental_order).
    """
    from .models import Transaction
    from rentals.models import RentalOrder, RentalLineItem

    with db_transaction.atomic():
        subtotal = sum(
            item['daily_rate'] * item['days'] * item['quantity']
            for item in items_data
        )
        txn = Transaction.objects.create(
            customer=customer,
            staff=staff,
            business=Transaction.Business.RENTAL,
            subtotal=subtotal,
            tax_amount=Decimal('0.00'),
            total=subtotal,
        )
        order = RentalOrder.objects.create(
            transaction=txn,
            customer=customer,
            date_out=date_out,
            date_due=date_due,
            deposit_amount=deposit_amount,
        )
        for item in items_data:
            RentalLineItem.objects.create(
                order=order,
                tent_type=item['tent_type'],
                quantity=item['quantity'],
                daily_rate=item['daily_rate'],
                days=item['days'],
                line_total=Decimal('0'),  # overwritten by RentalLineItem.save()
            )
        return txn, order


def create_print_job(customer, staff, notes, items_data):
    """Atomically create Transaction + PrintJob + PrintJobItems.

    items_data: list of dicts with keys variant, quantity, unit_price.
    Returns (transaction, print_job).
    """
    from .models import Transaction
    from printing.models import PrintJob, PrintJobItem

    with db_transaction.atomic():
        subtotal = sum(
            item['unit_price'] * item['quantity']
            for item in items_data
        )
        txn = Transaction.objects.create(
            customer=customer,
            staff=staff,
            business=Transaction.Business.PRINTING,
            subtotal=subtotal,
            tax_amount=Decimal('0.00'),
            total=subtotal,
        )
        job = PrintJob.objects.create(
            transaction=txn,
            customer=customer,
            notes=notes or '',
        )
        for item in items_data:
            PrintJobItem.objects.create(
                job=job,
                variant=item['variant'],
                quantity=item['quantity'],
                unit_price=item['unit_price'],
                line_total=Decimal('0'),  # overwritten by PrintJobItem.save()
            )
        return txn, job


def record_payment(transaction, amount, method, kind):
    """Record a payment against a transaction and update its status.

    Returns the new Payment instance.
    """
    from .models import Payment
    payment = Payment.objects.create(
        transaction=transaction,
        amount=amount,
        method=method,
        kind=kind,
    )
    _update_transaction_status(transaction)
    return payment


def _update_transaction_status(transaction):
    """Recompute Transaction.status from total payments received."""
    from django.db.models import Sum
    paid = (
        transaction.payments
        .filter(kind__in=['payment', 'deposit', 'downpayment'])
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )
    if paid >= transaction.total:
        transaction.status = transaction.Status.PAID
    elif paid > Decimal('0'):
        transaction.status = transaction.Status.PARTIALLY_PAID
    else:
        transaction.status = transaction.Status.OPEN
    transaction.save(update_fields=['status'])


def issue_receipt(transaction, email_customer=False):
    """Idempotently issue a receipt for a transaction.

    If a Receipt already exists for this transaction, returns it unchanged.
    Returns the Receipt instance.
    """
    from .models import Receipt, ActivityLog
    try:
        return transaction.receipt
    except Receipt.DoesNotExist:
        pass

    receipt = Receipt.objects.create(
        transaction=transaction,
        receipt_number=generate_receipt_number(),
    )
    ActivityLog.objects.create(
        action='receipt_issued',
        target_type='Receipt',
        target_id=receipt.pk,
    )
    if email_customer and transaction.customer and transaction.customer.email:
        send_receipt_email(receipt)
    return receipt
