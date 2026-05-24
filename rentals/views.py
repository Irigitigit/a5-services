from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.views import admin_required, staff_or_admin_required
from core.services import get_or_create_customer, create_rental_order, record_payment, issue_receipt

from .forms import TentTypeForm, CustomerLookupForm, RentalOrderForm, RentalLineItemFormSet, PaymentForm
from .models import TentType, RentalOrder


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


# ── Rental Order POS views ─────────────────────────────────────────────────────

@staff_or_admin_required
def rental_order_list(request):
    """GET /catalog/rental-orders/ — list all orders, newest first."""
    orders = (
        RentalOrder.objects
        .select_related('customer', 'transaction')
        .order_by('-created_at')
    )
    status_filter = request.GET.get('status', '')
    valid_statuses = dict(RentalOrder.Status.choices)
    if status_filter in valid_statuses:
        orders = orders.filter(status=status_filter)
    return render(request, 'rentals/rental_order_list.html', {
        'orders':        orders,
        'status_filter': status_filter,
        'status_tabs':   [('All', '')] + list(RentalOrder.Status.choices),
    })


@staff_or_admin_required
def rental_order_new(request):
    """GET /catalog/rental-orders/new/ — show form; POST creates order."""
    if request.method == 'POST':
        cust_form  = CustomerLookupForm(request.POST)
        order_form = RentalOrderForm(request.POST)
        formset    = RentalLineItemFormSet(request.POST, instance=None)
        if cust_form.is_valid() and order_form.is_valid() and formset.is_valid():
            customer = get_or_create_customer(**cust_form.cleaned_data)
            items_data = [
                f.cleaned_data for f in formset
                if f.cleaned_data
                and not f.cleaned_data.get('DELETE')
                and f.cleaned_data.get('tent_type')
            ]
            if not items_data:
                messages.error(request, 'Add at least one line item.')
            else:
                txn, order = create_rental_order(
                    customer=customer,
                    staff=request.user,
                    date_out=order_form.cleaned_data['date_out'],
                    date_due=order_form.cleaned_data['date_due'],
                    items_data=items_data,
                    deposit_amount=order_form.cleaned_data['deposit_amount'],
                )
                messages.success(request, f'Rental order #{order.pk} created.')
                return redirect('rentals:rental_order_detail', pk=order.pk)
    else:
        cust_form  = CustomerLookupForm()
        order_form = RentalOrderForm()
        formset    = RentalLineItemFormSet(instance=None)
    return render(request, 'rentals/rental_order_form.html', {
        'cust_form':  cust_form,
        'order_form': order_form,
        'formset':    formset,
    })


@staff_or_admin_required
def rental_order_detail(request, pk):
    """GET /catalog/rental-orders/<pk>/ — detail page with payments."""
    order    = get_object_or_404(RentalOrder, pk=pk)
    txn      = order.transaction
    payments = txn.payments.order_by('paid_at')
    pay_form = PaymentForm()
    try:
        receipt = txn.receipt
    except Exception:
        receipt = None
    return render(request, 'rentals/rental_order_detail.html', {
        'order':    order,
        'txn':      txn,
        'payments': payments,
        'pay_form': pay_form,
        'receipt':  receipt,
    })


@staff_or_admin_required
def rental_order_pay(request, pk):
    """POST /catalog/rental-orders/<pk>/pay/ — record a payment."""
    order = get_object_or_404(RentalOrder, pk=pk)
    if request.method != 'POST':
        return redirect('rentals:rental_order_detail', pk=pk)
    form = PaymentForm(request.POST)
    if form.is_valid():
        payment = record_payment(
            transaction=order.transaction,
            amount=form.cleaned_data['amount'],
            method=form.cleaned_data['method'],
            kind=form.cleaned_data['kind'],
        )
        # Auto-issue receipt when transaction becomes fully paid
        order.transaction.refresh_from_db()
        if order.transaction.status == order.transaction.Status.PAID:
            issue_receipt(order.transaction)
        messages.success(request, f'Payment of ₱{payment.amount} recorded.')
    else:
        messages.error(request, 'Invalid payment details.')
    return redirect('rentals:rental_order_detail', pk=pk)
