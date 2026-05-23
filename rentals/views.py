from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.views import admin_required

from .forms import TentTypeForm
from .models import TentType


@admin_required
def tent_type_list(request):
    """
    GET  /catalog/tent-types/  → list all tent types
    POST /catalog/tent-types/  → create a new tent type
    """
    if request.method == 'POST':
        form = TentTypeForm(request.POST)
        if form.is_valid():
            tt = form.save()
            messages.success(request, f'"{tt.name}" has been created.')
            return redirect('rentals:tent_type_list')
        # Validation failed — re-render the create form with errors
        return render(request, 'rentals/tent_type_form.html', {
            'form':         form,
            'action_label': 'Create Tent Type',
            'submit_url':   reverse('rentals:tent_type_list'),
            'cancel_url':   reverse('rentals:tent_type_list'),
        })
    tent_types = TentType.objects.order_by('name')
    return render(request, 'rentals/tent_type_list.html', {'tent_types': tent_types})


@admin_required
def tent_type_new(request):
    """GET /catalog/tent-types/new/ → blank create form (form POSTs to collection URL)."""
    form = TentTypeForm()
    return render(request, 'rentals/tent_type_form.html', {
        'form':         form,
        'action_label': 'Create Tent Type',
        'submit_url':   reverse('rentals:tent_type_list'),
        'cancel_url':   reverse('rentals:tent_type_list'),
    })


@admin_required
def tent_type_detail(request, pk):
    """
    GET  /catalog/tent-types/<pk>/  → redirect to edit form
    POST /catalog/tent-types/<pk>/  → update tent type
    """
    tent_type = get_object_or_404(TentType, pk=pk)
    if request.method == 'POST':
        form = TentTypeForm(request.POST, instance=tent_type)
        if form.is_valid():
            tt = form.save()
            messages.success(request, f'"{tt.name}" has been updated.')
            return redirect('rentals:tent_type_list')
        return render(request, 'rentals/tent_type_form.html', {
            'form':         form,
            'tent_type':    tent_type,
            'action_label': 'Save Changes',
            'submit_url':   reverse('rentals:tent_type_detail', args=[pk]),
            'cancel_url':   reverse('rentals:tent_type_list'),
        })
    # GET → redirect to edit form (no separate read-only detail view needed)
    return redirect('rentals:tent_type_edit', pk=pk)


@admin_required
def tent_type_edit(request, pk):
    """GET /catalog/tent-types/<pk>/edit/ → pre-filled edit form (POSTs to item URL)."""
    tent_type = get_object_or_404(TentType, pk=pk)
    form = TentTypeForm(instance=tent_type)
    return render(request, 'rentals/tent_type_form.html', {
        'form':         form,
        'tent_type':    tent_type,
        'action_label': 'Save Changes',
        'submit_url':   reverse('rentals:tent_type_detail', args=[pk]),
        'cancel_url':   reverse('rentals:tent_type_list'),
    })


@admin_required
def tent_type_delete(request, pk):
    """
    GET  /catalog/tent-types/<pk>/delete/  → confirmation page
    POST /catalog/tent-types/<pk>/delete/  → delete (blocked if active orders exist)
    """
    tent_type    = get_object_or_404(TentType, pk=pk)
    active_count = tent_type.rental_line_items.filter(
        order__status__in=['reserved', 'out', 'overdue']
    ).count()

    if request.method == 'POST':
        if active_count > 0:
            messages.error(
                request,
                f'Cannot delete "{tent_type.name}": '
                f'it has {active_count} active rental order(s). '
                'Close or return those orders first.'
            )
            return redirect('rentals:tent_type_list')
        name = tent_type.name
        tent_type.delete()
        messages.success(request, f'"{name}" has been deleted.')
        return redirect('rentals:tent_type_list')

    return render(request, 'rentals/tent_type_confirm_delete.html', {
        'tent_type':    tent_type,
        'active_count': active_count,
    })
