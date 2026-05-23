from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.views import admin_required

from .forms import PricingTierFormSet, ServiceForm, ServiceVariantForm
from .models import Service, ServiceVariant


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
