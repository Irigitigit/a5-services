import time
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django_ratelimit.decorators import ratelimit as _ratelimit

from core.models import ActivityLog, Customer, User
from printing.models import Service, ServiceVariant
from rentals.models import TentType

from allauth.account.views import LoginView as AllauthLoginView

from .forms import InquiryForm
from .models import Inquiry, InquiryMessage
from .services import send_inquiry_notification


# ── Customer login ────────────────────────────────────────────────────────────

class CustomerLoginView(AllauthLoginView):
    """Customer-facing login page at /signin/.

    Extends allauth's LoginView so email-based authentication works for accounts
    created without a memorable username (allauth auto-generates usernames for
    email-only signups). Post-login redirect is handled by CustomerAccountAdapter.

    Authenticated visitors are immediately redirected to prevent seeing the form.
    """
    template_name = 'website/customer_login.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if getattr(request.user, 'role', '') in ('staff', 'admin'):
                return redirect(reverse('core:dashboard'))
            return redirect(reverse('website:inquiry_mine'))
        return super().dispatch(request, *args, **kwargs)


# ── Decorators ────────────────────────────────────────────────────────────────

def staff_required(view_func):
    """Unauthenticated → login redirect. role='customer' → 403. Staff/admin → allow."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.role == 'customer':
            raise PermissionDenied('Staff access required.')
        return view_func(request, *args, **kwargs)
    return _wrapped


# ── Public views ──────────────────────────────────────────────────────────────

def landing_page(request):
    staff_available = User.objects.filter(
        is_available=True, role__in=['staff', 'admin']
    ).exists()
    return render(request, 'website/landing.html', {'staff_available': staff_available})


def services_page(request):
    printing_services = (
        Service.objects.filter(is_active=True)
        .prefetch_related(
            Prefetch(
                'variants',
                queryset=ServiceVariant.objects.filter(is_active=True),
            )
        )
    )
    tent_types = TentType.objects.all().order_by('name')
    return render(request, 'website/services.html', {
        'printing_services': printing_services,
        'tent_types': tent_types,
    })


def contact_page(request):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), login_url=reverse('website:customer_login'))
    if request.user.role != 'customer':
        raise PermissionDenied('This page is for customers only.')
    initial = {}
    try:
        cp = Customer.objects.get(account=request.user)
        initial = {'name': cp.name, 'email': cp.email}
    except Customer.DoesNotExist:
        pass
    form = InquiryForm(initial=initial)
    return render(request, 'website/contact.html', {'form': form})


def contact_thanks(request):
    return render(request, 'website/contact_thanks.html')


# ── Inquiry form submission ───────────────────────────────────────────────────

@_ratelimit(key='ip', rate='5/d', method='POST', block=False)
def inquiry_submit(request):
    """POST handler with honeypot + rate limiting. GET redirects to /contact/."""
    if request.method != 'POST':
        return redirect('website:contact')
    if getattr(request, 'limited', False):
        return HttpResponse('Too many requests. Please try again later.', status=429)
    # Time-based honeypot: silently discard submissions under 3 seconds
    loaded_at = request.POST.get('form_loaded_at', '')
    if loaded_at:
        try:
            elapsed = (time.time() * 1000) - float(loaded_at)
            if elapsed < 3000:
                return redirect('website:contact_thanks')  # silent discard
        except (ValueError, TypeError):
            pass
    if request.POST.get('website_url'):   # honeypot filled → discard silently
        return redirect('website:contact_thanks')
    form = InquiryForm(request.POST)
    if form.is_valid():
        inquiry = form.save(commit=False)
        if request.user.is_authenticated and request.user.role == 'customer':
            try:
                inquiry.customer = Customer.objects.get(account=request.user)
            except Customer.DoesNotExist:
                pass
        inquiry.save()
        InquiryMessage.objects.create(
            inquiry=inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            author=None,
            body=form.cleaned_data['message'],
        )
        send_inquiry_notification(inquiry)
        ActivityLog.objects.create(
            action='inquiry_submitted',
            target_type='Inquiry',
            target_id=inquiry.pk,
        )
        return redirect('website:contact_thanks')
    return render(request, 'website/contact.html', {'form': form})


# ── Staff views ───────────────────────────────────────────────────────────────

STATUS_TABS = [
    ('All', ''),
    ('New', 'new'),
    ('Contacted', 'contacted'),
    ('Converted', 'converted'),
    ('Closed', 'closed'),
]


@staff_required
def inquiry_list(request):
    status_filter = request.GET.get('status', '')
    if status_filter in dict(Inquiry.Status.choices):
        inquiries = Inquiry.objects.filter(status=status_filter).order_by('-created_at')
    else:
        inquiries = Inquiry.objects.filter(
            status__in=[Inquiry.Status.NEW, Inquiry.Status.CONTACTED]
        ).order_by('-created_at')
    new_count = Inquiry.objects.filter(status=Inquiry.Status.NEW).count()
    return render(request, 'website/inquiry_list.html', {
        'inquiries': inquiries,
        'status_filter': status_filter,
        'new_count': new_count,
        'status_tabs': STATUS_TABS,
        'current_status': status_filter,
    })


@staff_required
def inquiry_detail(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    thread = inquiry.messages.order_by('created_at')
    return render(request, 'website/inquiry_detail.html', {
        'inquiry': inquiry,
        'thread': thread,
        'status_choices': Inquiry.Status.choices,
    })


@_ratelimit(key='user_or_ip', rate='3/h', method='POST', block=True)
@staff_required
def inquiry_reply(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    if request.method != 'POST':
        return redirect('website:inquiry_detail', pk=pk)
    body = request.POST.get('body', '').strip()
    if not body:
        return redirect('website:inquiry_detail', pk=pk)
    InquiryMessage.objects.create(
        inquiry=inquiry,
        sender=InquiryMessage.Sender.STAFF,
        author=request.user,
        body=body,
    )
    if inquiry.status == Inquiry.Status.NEW:
        inquiry.status     = Inquiry.Status.CONTACTED
        inquiry.handled_by = request.user
        inquiry.handled_at = timezone.now()
        inquiry.save(update_fields=['status', 'handled_by', 'handled_at'])
    ActivityLog.objects.create(
        action='inquiry_replied',
        target_type='Inquiry',
        target_id=inquiry.pk,
        user=request.user,
    )
    return redirect('website:inquiry_detail', pk=pk)


@staff_required
def inquiry_status(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    if request.method != 'POST':
        return redirect('website:inquiry_detail', pk=pk)
    new_status = request.POST.get('new_status', '')
    valid_choices = dict(Inquiry.Status.choices)
    if new_status not in valid_choices:
        return redirect('website:inquiry_detail', pk=pk)
    old_status = inquiry.status
    inquiry.status = new_status
    update_fields = ['status']
    if new_status != Inquiry.Status.NEW and inquiry.handled_by is None:
        inquiry.handled_by = request.user
        inquiry.handled_at = timezone.now()
        update_fields += ['handled_by', 'handled_at']
    inquiry.save(update_fields=update_fields)
    ActivityLog.objects.create(
        action='inquiry_status_changed',
        target_type='Inquiry',
        target_id=inquiry.pk,
        user=request.user,
        detail=f'{old_status} → {new_status}',
    )
    return redirect('website:inquiry_detail', pk=pk)


@staff_required
def inquiry_convert(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    if request.method != 'POST':
        return redirect('website:inquiry_detail', pk=pk)
    customer = Customer.objects.filter(phone=inquiry.phone).first()
    if customer is None:
        customer = Customer.objects.create(
            name=inquiry.name,
            phone=inquiry.phone,
            email=inquiry.email,
        )
    inquiry.customer   = customer
    inquiry.status     = Inquiry.Status.CONVERTED
    inquiry.handled_by = request.user
    inquiry.handled_at = timezone.now()
    inquiry.save(update_fields=['customer', 'status', 'handled_by', 'handled_at'])
    ActivityLog.objects.create(
        action='inquiry_converted',
        target_type='Customer',
        target_id=customer.pk,
        user=request.user,
    )
    return redirect(reverse('admin:core_customer_change', args=[customer.pk]))


# ── Customer views ─────────────────────────────────────────────────────────────

def inquiry_mine(request):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), login_url=reverse('website:customer_login'))
    if request.user.role != 'customer':
        raise PermissionDenied
    try:
        customer = Customer.objects.get(account=request.user)
    except Customer.DoesNotExist:
        messages.warning(request, 'No customer profile is linked to your account yet.')
        return redirect('website:contact')
    inquiries = customer.inquiries.order_by('-created_at')
    return render(request, 'website/inquiry_mine.html', {'inquiries': inquiries})


def inquiry_mine_detail(request, pk):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), login_url=reverse('website:customer_login'))
    if request.user.role != 'customer':
        raise PermissionDenied
    try:
        customer = Customer.objects.get(account=request.user)
    except Customer.DoesNotExist:
        messages.warning(request, 'No customer profile is linked to your account yet.')
        return redirect('website:contact')
    inquiry  = get_object_or_404(Inquiry, pk=pk, customer=customer)
    thread   = inquiry.messages.order_by('created_at')
    return render(request, 'website/inquiry_mine_detail.html', {
        'inquiry':   inquiry,
        'replies':   thread,
        'can_reply': True,
    })


@_ratelimit(key='user_or_ip', rate='10/h', method='POST', block=True)
def inquiry_customer_reply(request, pk):
    """POST /inquiries/mine/<pk>/reply/ — customer sends a follow-up message.

    Ownership-scoped: only the customer who owns this inquiry may reply.
    GET requests redirect to the detail page (no separate form page needed).
    Empty bodies are silently ignored so accidental blank submits are harmless.
    No inquiry status change — that is the staff's responsibility.
    """
    if not request.user.is_authenticated or request.user.role != 'customer':
        raise PermissionDenied
    if request.method != 'POST':
        return redirect('website:inquiry_mine_detail', pk=pk)
    try:
        customer = Customer.objects.get(account=request.user)
    except Customer.DoesNotExist:
        return redirect('website:contact')
    inquiry = get_object_or_404(Inquiry, pk=pk, customer=customer)
    body = request.POST.get('body', '').strip()
    if body:
        InquiryMessage.objects.create(
            inquiry=inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            author=request.user,
            body=body,
        )
    return redirect('website:inquiry_mine_detail', pk=pk)
