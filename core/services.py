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
