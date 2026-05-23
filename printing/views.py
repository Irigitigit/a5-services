from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.views import admin_required, staff_or_admin_required
from core.services import get_or_create_customer, create_print_job, record_payment, issue_receipt

from .forms import (
    PricingTierFormSet, ServiceForm, ServiceVariantForm,
    CustomerLookupForm, PrintJobForm, PrintJobItemFormSet, PaymentForm,
)
from .models import Service, ServiceVariant, PrintJob


# ── Service views ──────────────────────────────────────────────────────────────

@admin_required
def service_list(request):
    """
    GET  /catalog/services/  → list all services
    POST /catalog/services/  → create a new service
    """
    if request.method == 'POST':
        form = ServiceForm(request.POST)
        if form.is_valid():
            svc = form.save()
            messages.success(request, f'"{svc.name}" has been created.')
            return redirect('printing:service_list')
        return render(request, 'printing/service_form.html', {
            'form':         form,
            'action_label': 'Create Service',
            'submit_url':   reverse('printing:service_list'),
            'cancel_url':   reverse('printing:service_list'),
        })
    services = Service.objects.prefetch_related('variants').order_by('category', 'name')
    return render(request, 'printing/service_list.html', {'services': services})


@admin_required
def service_new(request):
    """GET /catalog/services/new/ → blank form (POSTs to collection URL)."""
    form = ServiceForm()
    return render(request, 'printing/service_form.html', {
        'form':         form,
        'action_label': 'Create Service',
        'submit_url':   reverse('printing:service_list'),
        'cancel_url':   reverse('printing:service_list'),
    })


@admin_required
def service_detail(request, pk):
    """
    GET  /catalog/services/<pk>/  → detail page (service info + variants list)
    POST /catalog/services/<pk>/  → update service
    """
    service = get_object_or_404(Service, pk=pk)
    if request.method == 'POST':
        form = ServiceForm(request.POST, instance=service)
        if form.is_valid():
            svc = form.save()
            messages.success(request, f'"{svc.name}" has been updated.')
            return redirect('printing:service_detail', pk=pk)
        variants = service.variants.prefetch_related('pricing_tiers')
        return render(request, 'printing/service_detail.html', {
            'service':  service,
            'form':     form,
            'variants': variants,
        })
    form     = ServiceForm(instance=service)
    variants = service.variants.prefetch_related('pricing_tiers')
    return render(request, 'printing/service_detail.html', {
        'service':  service,
        'form':     form,
        'variants': variants,
    })


@admin_required
def service_edit(request, pk):
    """GET /catalog/services/<pk>/edit/ → pre-filled edit form (POSTs to item URL)."""
    service = get_object_or_404(Service, pk=pk)
    form    = ServiceForm(instance=service)
    return render(request, 'printing/service_form.html', {
        'form':         form,
        'service':      service,
        'action_label': 'Save Changes',
        'submit_url':   reverse('printing:service_detail', args=[pk]),
        'cancel_url':   reverse('printing:service_detail', args=[pk]),
    })


@admin_required
def service_delete(request, pk):
    """
    GET  /catalog/services/<pk>/delete/  → confirmation page
    POST /catalog/services/<pk>/delete/  → delete (blocked if variants exist)
    """
    service       = get_object_or_404(Service, pk=pk)
    variant_count = service.variants.count()

    if request.method == 'POST':
        if variant_count > 0:
            messages.error(
                request,
                f'Cannot delete "{service.name}": it has {variant_count} variant(s). '
                'Delete all variants first.'
            )
            return redirect('printing:service_list')
        name = service.name
        service.delete()
        messages.success(request, f'"{name}" has been deleted.')
        return redirect('printing:service_list')

    return render(request, 'printing/service_confirm_delete.html', {
        'service':       service,
        'variant_count': variant_count,
    })


# ── Variant views ──────────────────────────────────────────────────────────────

@admin_required
def variant_collection(request, service_pk):
    """POST /catalog/services/<pk>/variants/ → create variant + pricing tiers."""
    service = get_object_or_404(Service, pk=service_pk)
    if request.method != 'POST':
        return redirect('printing:service_detail', pk=service_pk)

    form    = ServiceVariantForm(request.POST)
    formset = PricingTierFormSet(request.POST)
    if form.is_valid() and formset.is_valid():
        variant         = form.save(commit=False)
        variant.service = service
        variant.save()
        formset.instance = variant
        formset.save()
        messages.success(request, f'"{variant.label}" has been created.')
        return redirect('printing:service_detail', pk=service_pk)

    return render(request, 'printing/variant_form.html', {
        'service':      service,
        'form':         form,
        'formset':      formset,
        'action_label': 'Add Variant',
        'submit_url':   reverse('printing:variant_collection', args=[service_pk]),
        'cancel_url':   reverse('printing:service_detail', args=[service_pk]),
    })


@admin_required
def variant_new(request, service_pk):
    """GET /catalog/services/<pk>/variants/new/ → blank form (POSTs to variant_collection)."""
    service = get_object_or_404(Service, pk=service_pk)
    form    = ServiceVariantForm()
    formset = PricingTierFormSet()
    return render(request, 'printing/variant_form.html', {
        'service':      service,
        'form':         form,
        'formset':      formset,
        'action_label': 'Add Variant',
        'submit_url':   reverse('printing:variant_collection', args=[service_pk]),
        'cancel_url':   reverse('printing:service_detail', args=[service_pk]),
    })


@admin_required
def variant_detail(request, service_pk, vpk):
    """
    GET  /catalog/services/<pk>/variants/<vpk>/  → redirect to edit form
    POST /catalog/services/<pk>/variants/<vpk>/  → update variant + pricing tiers
    """
    service = get_object_or_404(Service, pk=service_pk)
    variant = get_object_or_404(ServiceVariant, pk=vpk, service=service)

    if request.method == 'POST':
        form    = ServiceVariantForm(request.POST, instance=variant)
        formset = PricingTierFormSet(request.POST, instance=variant)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, f'"{variant.label}" has been updated.')
            return redirect('printing:service_detail', pk=service_pk)
        return render(request, 'printing/variant_form.html', {
            'service':      service,
            'variant':      variant,
            'form':         form,
            'formset':      formset,
            'action_label': 'Save Changes',
            'submit_url':   reverse('printing:variant_detail', args=[service_pk, vpk]),
            'cancel_url':   reverse('printing:service_detail', args=[service_pk]),
        })

    # GET → redirect to edit form
    return redirect('printing:variant_edit', service_pk=service_pk, vpk=vpk)


@admin_required
def variant_edit(request, service_pk, vpk):
    """GET /catalog/services/<pk>/variants/<vpk>/edit/ → pre-filled form with pricing tiers."""
    service = get_object_or_404(Service, pk=service_pk)
    variant = get_object_or_404(ServiceVariant, pk=vpk, service=service)
    form    = ServiceVariantForm(instance=variant)
    formset = PricingTierFormSet(instance=variant)
    return render(request, 'printing/variant_form.html', {
        'service':      service,
        'variant':      variant,
        'form':         form,
        'formset':      formset,
        'action_label': 'Save Changes',
        'submit_url':   reverse('printing:variant_detail', args=[service_pk, vpk]),
        'cancel_url':   reverse('printing:service_detail', args=[service_pk]),
    })


@admin_required
def variant_delete(request, service_pk, vpk):
    """
    GET  /catalog/services/<pk>/variants/<vpk>/delete/  → confirmation
    POST /catalog/services/<pk>/variants/<vpk>/delete/  → delete (guarded)
    """
    service      = get_object_or_404(Service, pk=service_pk)
    variant      = get_object_or_404(ServiceVariant, pk=vpk, service=service)
    active_items = variant.print_job_items.count()

    if request.method == 'POST':
        if active_items > 0:
            messages.error(
                request,
                f'Cannot delete "{variant.label}": it is used in {active_items} print job item(s).'
            )
            return redirect('printing:service_detail', pk=service_pk)
        label = variant.label
        variant.delete()
        messages.success(request, f'"{label}" has been deleted.')
        return redirect('printing:service_detail', pk=service_pk)

    return render(request, 'printing/variant_confirm_delete.html', {
        'service':      service,
        'variant':      variant,
        'active_items': active_items,
    })


# ── Print Job POS views ────────────────────────────────────────────────────────

@staff_or_admin_required
def print_job_list(request):
    """GET /catalog/print-jobs/ — list all print jobs, newest first."""
    jobs = (
        PrintJob.objects
        .select_related('customer', 'transaction')
        .order_by('-created_at')
    )
    status_filter = request.GET.get('status', '')
    valid = dict(PrintJob.Status.choices)
    if status_filter in valid:
        jobs = jobs.filter(status=status_filter)
    return render(request, 'printing/print_job_list.html', {
        'jobs':          jobs,
        'status_filter': status_filter,
        'status_tabs':   [('All', '')] + list(PrintJob.Status.choices),
    })


@staff_or_admin_required
def print_job_new(request):
    """GET /catalog/print-jobs/new/ — show form; POST creates print job."""
    if request.method == 'POST':
        cust_form = CustomerLookupForm(request.POST)
        job_form  = PrintJobForm(request.POST)
        formset   = PrintJobItemFormSet(request.POST, instance=None)
        if cust_form.is_valid() and job_form.is_valid() and formset.is_valid():
            customer = get_or_create_customer(**cust_form.cleaned_data)
            items_data = [
                f.cleaned_data for f in formset
                if f.cleaned_data
                and not f.cleaned_data.get('DELETE')
                and f.cleaned_data.get('variant')
            ]
            if not items_data:
                messages.error(request, 'Add at least one item.')
            else:
                txn, job = create_print_job(
                    customer=customer,
                    staff=request.user,
                    notes=job_form.cleaned_data.get('notes', ''),
                    items_data=items_data,
                )
                messages.success(request, f'Print job #{job.pk} created.')
                return redirect('printing:print_job_detail', pk=job.pk)
    else:
        cust_form = CustomerLookupForm()
        job_form  = PrintJobForm()
        formset   = PrintJobItemFormSet(instance=None)
    return render(request, 'printing/print_job_form.html', {
        'cust_form': cust_form,
        'job_form':  job_form,
        'formset':   formset,
    })


@staff_or_admin_required
def print_job_detail(request, pk):
    """GET /catalog/print-jobs/<pk>/ — detail page with payments and status."""
    job      = get_object_or_404(PrintJob, pk=pk)
    txn      = job.transaction
    payments = txn.payments.order_by('paid_at')
    pay_form = PaymentForm()
    try:
        receipt = txn.receipt
    except Exception:
        receipt = None
    return render(request, 'printing/print_job_detail.html', {
        'job':            job,
        'txn':            txn,
        'payments':       payments,
        'pay_form':       pay_form,
        'receipt':        receipt,
        'status_choices': PrintJob.Status.choices,
    })


@staff_or_admin_required
def print_job_pay(request, pk):
    """POST /catalog/print-jobs/<pk>/pay/ — record a payment."""
    job = get_object_or_404(PrintJob, pk=pk)
    if request.method != 'POST':
        return redirect('printing:print_job_detail', pk=pk)
    form = PaymentForm(request.POST)
    if form.is_valid():
        payment = record_payment(
            transaction=job.transaction,
            amount=form.cleaned_data['amount'],
            method=form.cleaned_data['method'],
            kind=form.cleaned_data['kind'],
        )
        messages.success(request, f'Payment of ₱{payment.amount} recorded.')
    else:
        messages.error(request, 'Invalid payment details.')
    return redirect('printing:print_job_detail', pk=pk)


@staff_or_admin_required
def print_job_receipt(request, pk):
    """POST to issue receipt; GET redirects to existing receipt or back to detail."""
    job = get_object_or_404(PrintJob, pk=pk)
    if request.method == 'POST':
        receipt = issue_receipt(job.transaction)
        messages.success(request, f'Receipt {receipt.receipt_number} issued.')
        return redirect('core:receipt_pdf', receipt_number=receipt.receipt_number)
    # GET — redirect to existing receipt or back to detail
    try:
        receipt = job.transaction.receipt
        return redirect('core:receipt_pdf', receipt_number=receipt.receipt_number)
    except Exception:
        messages.error(request, 'No receipt issued yet.')
        return redirect('printing:print_job_detail', pk=pk)


@staff_or_admin_required
def print_job_status(request, pk):
    """POST /catalog/print-jobs/<pk>/status/ — update job status."""
    job = get_object_or_404(PrintJob, pk=pk)
    if request.method != 'POST':
        return redirect('printing:print_job_detail', pk=pk)
    new_status = request.POST.get('status', '')
    valid = dict(PrintJob.Status.choices)
    if new_status in valid:
        job.status = new_status
        job.save(update_fields=['status'])
        messages.success(request, f'Status updated to {valid[new_status]}.')
    else:
        messages.error(request, 'Invalid status value.')
    return redirect('printing:print_job_detail', pk=pk)
