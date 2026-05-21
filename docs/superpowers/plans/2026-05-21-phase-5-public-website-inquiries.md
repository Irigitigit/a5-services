# Phase 5 — Public Website & Customer Inquiries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the `website` app — public landing/services/contact pages, a two-way inquiry system, Google social login for customers, staff inquiry workflow, email notifications, and inquiry reporting wired into the dashboard.

**Architecture:** The `website` app is the sole public surface and owns all inquiry-related models, views, and email helpers. `core/reports.py` gains an inquiry funnel function and the dashboard gains an Open Inquiries tile. The dashboard URL moves from `/` to `/dashboard/` so the public landing page can occupy `/`.

**Tech Stack:** Django 4.2 LTS, Python 3.11+, django-allauth (Google OAuth), django-ratelimit (5 req/h per IP on the inquiry form), SQLite (dev). Baseline: 153 tests. Target: ~230.

---

## File & Folder Map

| File | Action | Responsibility |
|---|---|---|
| `website/models.py` | Modify | `Inquiry` + `InquiryMessage` |
| `website/admin.py` | Modify | Register `InquiryAdmin` with `InquiryMessageInline` |
| `website/adapters.py` | Create | `CustomerSocialAccountAdapter` |
| `website/forms.py` | Create | `InquiryForm` (ModelForm + honeypot) |
| `website/services.py` | Create | `send_inquiry_notification`, `send_reminder_email`, `_staff_recipients` |
| `website/urls.py` | Create | All website URL patterns |
| `website/views.py` | Modify | All public, staff, and customer views; `staff_required` decorator |
| `website/management/commands/send_inquiry_reminders.py` | Modify | Replace stub with full implementation |
| `website/migrations/0001_inquiry.py` | Create (generated) | Inquiry table |
| `website/migrations/0002_inquirymessage.py` | Create (generated) | InquiryMessage table |
| `website/tests/` | Create package (delete `tests.py`) | Test package |
| `website/tests/test_models.py` | Create | Model creation, defaults, `__str__`, choices |
| `website/tests/test_views_public.py` | Create | Public page 200s, form GET/POST, honeypot, rate limit |
| `website/tests/test_views_staff.py` | Create | Auth, staff access, reply, status, convert |
| `website/tests/test_views_customer.py` | Create | Customer-only views, access control |
| `website/tests/test_services.py` | Create | Email helpers |
| `website/tests/test_management.py` | Create | Management command logic |
| `website/tests/test_adapters.py` | Create | Adapter role + Customer record |
| `website/templates/website/base.html` | Create | Public nav (logo, services, contact, login/logout) |
| `website/templates/website/landing.html` | Create | Availability indicator + CTAs |
| `website/templates/website/services.html` | Create | Printing + tent showcase |
| `website/templates/website/contact.html` | Create | Contact info + inquiry form |
| `website/templates/website/contact_thanks.html` | Create | Post-submission thank you |
| `website/templates/website/inquiry_list.html` | Create | Staff inquiry table |
| `website/templates/website/inquiry_detail.html` | Create | Staff thread + reply form |
| `website/templates/website/inquiry_mine.html` | Create | Customer own inquiry list |
| `website/templates/website/inquiry_mine_detail.html` | Create | Customer read-only thread |
| `website/templates/website/email/inquiry_notification.txt` | Create | New inquiry email |
| `website/templates/website/email/inquiry_reminder.txt` | Create | Reminder email |
| `config/settings.py` | Modify | Allauth apps/middleware/settings, `LOGIN_REDIRECT_URL`, `RATELIMIT_ENABLE` |
| `config/urls.py` | Modify | Add `website.urls` at `/`, add `allauth.urls` at `/accounts/` |
| `core/urls.py` | Modify | Move dashboard to `/dashboard/`, add `reports/inquiries/` |
| `core/reports.py` | Modify | Add `open_inquiries` to dashboard stats; add `get_inquiry_funnel` |
| `core/views.py` | Modify | Add `report_inquiries` view |
| `core/templates/core/dashboard.html` | Modify | Wire open_inquiries tile |
| `core/templates/core/base.html` | Modify | Add Inquiries nav link |
| `core/templates/core/reports/inquiries.html` | Create | Inquiry funnel report |
| `core/tests/test_views.py` | Modify | Fix dashboard redirect assertion; add inquiry report tests |
| `core/tests/test_reports.py` | Modify | Add `get_inquiry_funnel` tests |

---

## Task 1: Inquiry & InquiryMessage Models + Admin + Test Infrastructure

**Files:**
- Delete: `website/tests.py`
- Create: `website/tests/__init__.py`, `website/tests/test_models.py`
- Modify: `website/models.py`
- Modify: `website/admin.py`
- Create: `website/migrations/0001_inquiry.py`, `website/migrations/0002_inquirymessage.py` (generated)

- [ ] **Step 1: Set up tests package**

```powershell
cd D:\System_Project
.\venv\Scripts\Activate.ps1
Remove-Item website\tests.py
New-Item -ItemType Directory -Force website\tests
New-Item -ItemType File website\tests\__init__.py
```

- [ ] **Step 2: Write the failing tests**

Create `website/tests/test_models.py`:

```python
from django.test import TestCase
from django.utils import timezone

from core.models import Customer, User
from website.models import Inquiry, InquiryMessage


class InquiryModelTest(TestCase):
    def test_create_inquiry_minimal(self):
        inq = Inquiry.objects.create(
            name='Juan dela Cruz',
            phone='09171234567',
            service_interested=Inquiry.ServiceInterested.RENTAL,
            message='I need 5 tents for a wedding.',
        )
        self.assertEqual(inq.status, Inquiry.Status.NEW)
        self.assertEqual(inq.email, '')
        self.assertIsNone(inq.customer)
        self.assertIsNone(inq.handled_by)
        self.assertIsNone(inq.handled_at)
        self.assertIsNone(inq.last_reminder_at)
        self.assertIsNotNone(inq.created_at)

    def test_str_includes_name(self):
        inq = Inquiry.objects.create(
            name='Maria Santos',
            phone='09179999999',
            service_interested=Inquiry.ServiceInterested.PRINTING,
            message='I need flyers.',
        )
        self.assertIn('Maria Santos', str(inq))

    def test_all_status_choices(self):
        choices = [c.value for c in Inquiry.Status]
        for expected in ('new', 'contacted', 'converted', 'closed'):
            self.assertIn(expected, choices)

    def test_all_service_interested_choices(self):
        choices = [c.value for c in Inquiry.ServiceInterested]
        for expected in ('rental', 'printing', 'general'):
            self.assertIn(expected, choices)

    def test_no_updated_at(self):
        inq = Inquiry.objects.create(
            name='Test',
            phone='0',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Hello',
        )
        self.assertFalse(hasattr(inq, 'updated_at'))

    def test_linked_to_customer(self):
        customer = Customer.objects.create(name='Linked', phone='0917')
        inq = Inquiry.objects.create(
            name='Linked',
            phone='0917',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Test',
            customer=customer,
        )
        self.assertEqual(inq.customer, customer)


class InquiryMessageModelTest(TestCase):
    def setUp(self):
        self.inquiry = Inquiry.objects.create(
            name='Test',
            phone='0',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Hello',
        )

    def test_create_customer_message(self):
        msg = InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            body='Hello, I need tents.',
        )
        self.assertIsNone(msg.author)
        self.assertIsNotNone(msg.created_at)
        self.assertFalse(hasattr(msg, 'updated_at'))

    def test_create_staff_message(self):
        staff = User.objects.create_user(
            username='staff1', password='pass', role='staff'
        )
        msg = InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.STAFF,
            author=staff,
            body='We can help you.',
        )
        self.assertEqual(msg.author, staff)

    def test_str_is_sender_and_snippet(self):
        msg = InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            body='Test message body',
        )
        self.assertIn('Customer', str(msg))
```

- [ ] **Step 3: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_models -v 2
```
Expected: `ImportError` — Inquiry not defined yet.

- [ ] **Step 4: Write models in `website/models.py`**

Replace the entire file:

```python
from django.conf import settings
from django.db import models

from core.models import Customer


class Inquiry(models.Model):
    class ServiceInterested(models.TextChoices):
        RENTAL   = 'rental',   'Tent Rental'
        PRINTING = 'printing', 'Printing'
        GENERAL  = 'general',  'General'

    class Status(models.TextChoices):
        NEW       = 'new',       'New'
        CONTACTED = 'contacted', 'Contacted'
        CONVERTED = 'converted', 'Converted'
        CLOSED    = 'closed',    'Closed'

    customer           = models.ForeignKey(
        Customer, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='inquiries'
    )
    name               = models.CharField(max_length=200)
    phone              = models.CharField(max_length=20)
    email              = models.EmailField(blank=True)
    service_interested = models.CharField(
        max_length=10, choices=ServiceInterested.choices
    )
    message            = models.TextField()
    status             = models.CharField(
        max_length=10, choices=Status.choices, default=Status.NEW
    )
    handled_by         = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='handled_inquiries'
    )
    handled_at         = models.DateTimeField(null=True, blank=True)
    last_reminder_at   = models.DateTimeField(null=True, blank=True)
    created_at         = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Inquiry #{self.pk} — {self.name} ({self.get_status_display()})"


class InquiryMessage(models.Model):
    class Sender(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        STAFF    = 'staff',    'Staff'

    inquiry = models.ForeignKey(
        Inquiry, on_delete=models.CASCADE, related_name='messages'
    )
    sender  = models.CharField(max_length=10, choices=Sender.choices)
    author  = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='inquiry_messages'
    )
    body       = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_sender_display()} — {self.body[:40]}"
```

- [ ] **Step 5: Register in `website/admin.py`**

Replace the entire file:

```python
from django.contrib import admin

from .models import Inquiry, InquiryMessage


class InquiryMessageInline(admin.TabularInline):
    model           = InquiryMessage
    extra           = 0
    readonly_fields = ('sender', 'author', 'created_at')
    fields          = ('sender', 'author', 'body', 'created_at')


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display    = ('name', 'phone', 'service_interested', 'status', 'created_at')
    list_filter     = ('status', 'service_interested')
    search_fields   = ('name', 'phone', 'email')
    readonly_fields = ('created_at', 'handled_at', 'last_reminder_at')
    inlines         = [InquiryMessageInline]
```

- [ ] **Step 6: Create and apply migrations**

```powershell
python manage.py makemigrations website
python manage.py migrate
```
Expected: `website/migrations/0001_initial.py` created (contains both models), applied cleanly.

- [ ] **Step 7: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_models -v 2
```
Expected: 9 tests pass.

- [ ] **Step 8: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 153 + 9 = 162 tests pass.

- [ ] **Step 9: Commit**

```powershell
git add website/models.py website/admin.py website/migrations/ website/tests/
git commit -m "feat(website): add Inquiry and InquiryMessage models"
```

---

## Task 2: Configuration + URL Routing Overhaul

**Files:**
- Modify: `config/settings.py`
- Modify: `config/urls.py`
- Modify: `core/urls.py`
- Modify: `core/tests/test_views.py` (fix redirect assertion)

- [ ] **Step 1: Install packages**

```powershell
pip install django-allauth django-ratelimit
pip freeze | Select-String "allauth|ratelimit"
```
Expected: lines for `django-allauth` and `django-ratelimit` appear.

- [ ] **Step 2: Update `config/settings.py`**

Replace the `INSTALLED_APPS` list, add to `MIDDLEWARE`, add new settings blocks. Apply these changes:

**Replace the `INSTALLED_APPS` block:**

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    # project apps
    'core',
    'rentals',
    'printing',
    'website',
    # django-allauth
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]
```

**Replace the `MIDDLEWARE` block:**

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]
```

**Replace the `AUTH_REDIRECTS` block at the bottom of settings.py (lines 158-159):**

```python
# Auth redirects
LOGIN_REDIRECT_URL    = '/dashboard/'
LOGOUT_REDIRECT_URL   = '/accounts/login/'

# django-allauth
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]
ACCOUNT_EMAIL_REQUIRED          = True
ACCOUNT_USERNAME_REQUIRED       = False
ACCOUNT_AUTHENTICATION_METHOD   = 'username_email'
ACCOUNT_LOGOUT_REDIRECT_URL     = '/'
SOCIALACCOUNT_AUTO_SIGNUP       = True
SOCIALACCOUNT_EMAIL_REQUIRED    = True
SOCIALACCOUNT_ADAPTER           = 'website.adapters.CustomerSocialAccountAdapter'
SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'APP': {
            'client_id': config('GOOGLE_CLIENT_ID', default=''),
            'secret':    config('GOOGLE_CLIENT_SECRET', default=''),
            'key':       '',
        },
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online'},
    }
}

# django-ratelimit (set False in tests via override_settings)
RATELIMIT_ENABLE = True
```

- [ ] **Step 3: Update `config/urls.py`**

Replace the entire file:

```python
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),  # staff login/logout — listed first
    path('accounts/', include('allauth.urls')),               # social routes — listed second
    path('', include('website.urls')),
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

- [ ] **Step 4: Update `core/urls.py`**

Replace the entire file:

```python
from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('reports/sales/',      views.report_sales,     name='report_sales'),
    path('reports/products/',   views.report_products,  name='report_products'),
    path('reports/staff/',      views.report_staff,     name='report_staff'),
    path('reports/balances/',   views.report_balances,  name='report_balances'),
    path('reports/tents/',      views.report_tents,     name='report_tents'),
    path('reports/inquiries/',  views.report_inquiries, name='report_inquiries'),
]
```

Note: `report_inquiries` view does not exist yet — it will be added in Task 10. The URL is declared now so the URL conf resolves correctly once the view is added.

- [ ] **Step 5: Fix the dashboard redirect assertion in `core/tests/test_views.py`**

Find line 27 and update it:

```python
# OLD:
self.assertRedirects(response, '/accounts/login/?next=/')
# NEW:
self.assertRedirects(response, '/accounts/login/?next=/dashboard/')
```

- [ ] **Step 6: Create a stub `report_inquiries` view in `core/views.py`**

Add this stub at the bottom of `core/views.py` so the URL declaration in Step 4 doesn't cause an import error. The real implementation comes in Task 10.

```python
@admin_required
def report_inquiries(request):
    # Full implementation in Task 10
    from django.http import HttpResponse
    return HttpResponse('Coming in Task 10', status=200)
```

- [ ] **Step 7: Run allauth migrations and seed Site object**

```powershell
python manage.py migrate
```
Expected: allauth, account, socialaccount tables created.

```powershell
python manage.py shell -c "
from django.contrib.sites.models import Site
Site.objects.update_or_create(pk=1, defaults={'domain': 'localhost', 'name': 'localhost'})
print('Site ok')
"
```
Expected: `Site ok`

- [ ] **Step 8: Run full test suite**

```powershell
python manage.py test -v 2
```
Expected: 162 tests pass (the one updated assertion now passes for the new URL).

- [ ] **Step 9: Commit**

```powershell
git add config/settings.py config/urls.py core/urls.py core/views.py core/tests/test_views.py
git commit -m "feat(config): install allauth, move dashboard to /dashboard/, wire website URLs"
```

---

## Task 3: Public Pages — Landing, Services, Contact (GET)

**Files:**
- Create: `website/urls.py`
- Modify: `website/views.py`
- Create: all templates under `website/templates/website/`
- Create: `website/tests/test_views_public.py` (partial — GET tests only)

- [ ] **Step 1: Write failing GET tests**

Create `website/tests/test_views_public.py`:

```python
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import User
from printing.models import Service, ServiceVariant
from rentals.models import TentType


class LandingPageTest(TestCase):
    def test_public_access_no_login(self):
        response = self.client.get(reverse('website:landing'))
        self.assertEqual(response.status_code, 200)

    def test_uses_landing_template(self):
        response = self.client.get(reverse('website:landing'))
        self.assertTemplateUsed(response, 'website/landing.html')

    def test_staff_available_true_in_context(self):
        User.objects.create_user(
            username='avail_staff', password='x', role='staff', is_available=True
        )
        response = self.client.get(reverse('website:landing'))
        self.assertTrue(response.context['staff_available'])

    def test_staff_available_false_when_no_staff(self):
        response = self.client.get(reverse('website:landing'))
        self.assertFalse(response.context['staff_available'])


class ServicesPageTest(TestCase):
    def test_public_access(self):
        response = self.client.get(reverse('website:services'))
        self.assertEqual(response.status_code, 200)

    def test_uses_services_template(self):
        response = self.client.get(reverse('website:services'))
        self.assertTemplateUsed(response, 'website/services.html')

    def test_context_has_printing_services_and_tent_types(self):
        svc = Service.objects.create(
            name='Paper Printing',
            category=Service.Category.PAPER_PRINTING,
            unit=Service.Unit.PER_PAGE,
        )
        ServiceVariant.objects.create(
            service=svc, label='A4 Color', unit_price='5.00'
        )
        TentType.objects.create(name='4x4 Tent', default_daily_rate='500.00')
        response = self.client.get(reverse('website:services'))
        self.assertIn('printing_services', response.context)
        self.assertIn('tent_types', response.context)
        self.assertEqual(response.context['printing_services'].count(), 1)
        self.assertEqual(response.context['tent_types'].count(), 1)

    def test_inactive_services_excluded(self):
        Service.objects.create(
            name='Hidden',
            category=Service.Category.STICKER,
            unit=Service.Unit.PER_SHEET,
            is_active=False,
        )
        response = self.client.get(reverse('website:services'))
        self.assertEqual(response.context['printing_services'].count(), 0)


class ContactPageTest(TestCase):
    def test_public_access(self):
        response = self.client.get(reverse('website:contact'))
        self.assertEqual(response.status_code, 200)

    def test_uses_contact_template(self):
        response = self.client.get(reverse('website:contact'))
        self.assertTemplateUsed(response, 'website/contact.html')

    def test_form_in_context(self):
        response = self.client.get(reverse('website:contact'))
        self.assertIn('form', response.context)


class ContactThanksTest(TestCase):
    def test_public_access(self):
        response = self.client.get(reverse('website:contact_thanks'))
        self.assertEqual(response.status_code, 200)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_views_public -v 2
```
Expected: `NoReverseMatch` — website URL names not defined yet.

- [ ] **Step 3: Create `website/urls.py`**

```python
from django.urls import path
from . import views

app_name = 'website'

urlpatterns = [
    # Public pages
    path('',                views.landing_page,    name='landing'),
    path('services/',       views.services_page,   name='services'),
    path('contact/',        views.contact_page,    name='contact'),
    path('contact/thanks/', views.contact_thanks,  name='contact_thanks'),

    # Inquiry form submission (POST)
    path('inquiry/submit/', views.inquiry_submit,  name='inquiry_submit'),

    # Staff inquiry management
    path('inquiries/',                     views.inquiry_list,    name='inquiry_list'),
    path('inquiries/<int:pk>/',            views.inquiry_detail,  name='inquiry_detail'),
    path('inquiries/<int:pk>/reply/',      views.inquiry_reply,   name='inquiry_reply'),
    path('inquiries/<int:pk>/status/',     views.inquiry_status,  name='inquiry_status'),
    path('inquiries/<int:pk>/convert/',    views.inquiry_convert, name='inquiry_convert'),

    # Customer history
    path('inquiries/mine/',              views.inquiry_mine,        name='inquiry_mine'),
    path('inquiries/mine/<int:pk>/',     views.inquiry_mine_detail, name='inquiry_mine_detail'),
]
```

- [ ] **Step 4: Write public views in `website/views.py`**

Replace the entire file:

```python
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render

from core.models import Customer, User
from printing.models import Service, ServiceVariant
from rentals.models import TentType

from .models import Inquiry, InquiryMessage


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
    staff_available = User.objects.filter(is_available=True).exists()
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
    from .forms import InquiryForm
    initial = {}
    if request.user.is_authenticated and request.user.role == 'customer':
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

def inquiry_submit(request):
    """POST handler with rate limiting. GET redirects to /contact/."""
    from django_ratelimit.decorators import ratelimit
    # Applied manually so we can return 429 cleanly
    if request.method != 'POST':
        return redirect('website:contact')
    from .forms import InquiryForm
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
        from .services import send_inquiry_notification
        send_inquiry_notification(inquiry)
        from core.models import ActivityLog
        ActivityLog.objects.create(
            action='inquiry_submitted',
            target_type='Inquiry',
            target_id=inquiry.pk,
        )
        return redirect('website:contact_thanks')
    return render(request, 'website/contact.html', {'form': form})


# ── Staff views ───────────────────────────────────────────────────────────────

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
    })


@staff_required
def inquiry_detail(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    messages = inquiry.messages.order_by('created_at')
    return render(request, 'website/inquiry_detail.html', {
        'inquiry': inquiry,
        'messages': messages,
    })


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
        from django.utils import timezone
        inquiry.status     = Inquiry.Status.CONTACTED
        inquiry.handled_by = request.user
        inquiry.handled_at = timezone.now()
        inquiry.save(update_fields=['status', 'handled_by', 'handled_at'])
    from core.models import ActivityLog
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
    if new_status != Inquiry.Status.NEW and inquiry.handled_by is None:
        from django.utils import timezone
        inquiry.handled_by = request.user
        inquiry.handled_at = timezone.now()
    inquiry.save()
    from core.models import ActivityLog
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
    from django.utils import timezone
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
    inquiry.save()
    from core.models import ActivityLog
    ActivityLog.objects.create(
        action='inquiry_converted',
        target_type='Customer',
        target_id=customer.pk,
        user=request.user,
    )
    return redirect(f'/admin/core/customer/{customer.pk}/change/')


# ── Customer views ─────────────────────────────────────────────────────────────

def inquiry_mine(request):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if request.user.role != 'customer':
        raise PermissionDenied
    customer = get_object_or_404(Customer, account=request.user)
    inquiries = customer.inquiries.order_by('-created_at')
    return render(request, 'website/inquiry_mine.html', {'inquiries': inquiries})


def inquiry_mine_detail(request, pk):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if request.user.role != 'customer':
        raise PermissionDenied
    customer = get_object_or_404(Customer, account=request.user)
    inquiry  = get_object_or_404(Inquiry, pk=pk, customer=customer)
    messages = inquiry.messages.order_by('created_at')
    return render(request, 'website/inquiry_mine_detail.html', {
        'inquiry':  inquiry,
        'messages': messages,
    })
```

- [ ] **Step 5: Create public templates**

Create directory structure:
```powershell
New-Item -ItemType Directory -Force website\templates\website\email
```

Create `website/templates/website/base.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Tent & Print Services{% endblock %}</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="min-h-screen bg-gray-50">
    <nav class="bg-white shadow-sm border-b border-gray-200">
        <div class="max-w-5xl mx-auto px-4 flex justify-between items-center h-14 text-sm">
            <div class="flex items-center gap-6">
                <a href="{% url 'website:landing' %}" class="font-bold text-gray-900 text-base">Tent & Print</a>
                <a href="{% url 'website:services' %}" class="text-gray-600 hover:text-blue-600">Services</a>
                <a href="{% url 'website:contact' %}" class="text-gray-600 hover:text-blue-600">Contact</a>
            </div>
            <div class="flex items-center gap-4 text-gray-600">
                {% if request.user.is_authenticated and request.user.role == 'customer' %}
                    <a href="{% url 'website:inquiry_mine' %}" class="hover:text-blue-600">My Inquiries</a>
                    <a href="{% url 'account_logout' %}" class="hover:text-gray-900">Sign out</a>
                {% else %}
                    <a href="{% url 'socialaccount_signup' %}" class="hover:text-blue-600">Sign in with Google</a>
                {% endif %}
            </div>
        </div>
    </nav>
    <main class="max-w-5xl mx-auto px-4 py-8">
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

Create `website/templates/website/landing.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Home — Tent & Print Services{% endblock %}
{% block content %}
<div class="text-center py-12">
    <h1 class="text-4xl font-bold text-gray-900 mb-4">Tent Rental & Printing Services</h1>
    <p class="text-lg text-gray-600 mb-6">Quality services for events, printing, and more.</p>
    {% if staff_available %}
        <div class="inline-flex items-center gap-2 bg-green-100 text-green-800 px-4 py-2 rounded-full text-sm font-medium mb-6">
            <span class="w-2 h-2 bg-green-500 rounded-full"></span>
            We're available — send us a message!
        </div>
    {% else %}
        <div class="inline-flex items-center gap-2 bg-gray-100 text-gray-600 px-4 py-2 rounded-full text-sm font-medium mb-6">
            <span class="w-2 h-2 bg-gray-400 rounded-full"></span>
            Leave a message and we'll get back to you.
        </div>
    {% endif %}
    <div class="flex justify-center gap-4">
        <a href="{% url 'website:services' %}" class="bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700">View Our Services</a>
        <a href="{% url 'website:contact' %}" class="bg-gray-200 text-gray-800 px-6 py-3 rounded-lg hover:bg-gray-300">Send an Inquiry</a>
    </div>
</div>
{% endblock %}
```

Create `website/templates/website/services.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Services — Tent & Print{% endblock %}
{% block content %}
<h1 class="text-3xl font-bold text-gray-900 mb-8">Our Services</h1>

<section class="mb-10">
    <h2 class="text-2xl font-semibold text-gray-800 mb-4">Printing Services</h2>
    {% for service in printing_services %}
    <div class="bg-white rounded-lg shadow-sm p-5 mb-4">
        <h3 class="text-lg font-semibold text-gray-800">{{ service.name }}</h3>
        <div class="mt-2 space-y-1">
            {% for variant in service.variants.all %}
            <div class="flex justify-between text-sm text-gray-600">
                <span>{{ variant.label }}</span>
                <span class="font-medium">₱{{ variant.unit_price|floatformat:2 }} / {{ service.get_unit_display }}</span>
            </div>
            {% endfor %}
        </div>
    </div>
    {% empty %}
    <p class="text-gray-500">No printing services available.</p>
    {% endfor %}
</section>

<section>
    <h2 class="text-2xl font-semibold text-gray-800 mb-4">Tent Rentals</h2>
    <div class="bg-white rounded-lg shadow-sm overflow-hidden">
        <table class="w-full text-sm">
            <thead class="bg-gray-50">
                <tr><th class="text-left p-3 text-gray-600">Type</th><th class="text-right p-3 text-gray-600">Daily Rate</th></tr>
            </thead>
            <tbody>
                {% for tt in tent_types %}
                <tr class="border-t border-gray-100">
                    <td class="p-3 text-gray-800">{{ tt.name }}</td>
                    <td class="p-3 text-right text-gray-700 font-medium">₱{{ tt.default_daily_rate|floatformat:2 }}</td>
                </tr>
                {% empty %}
                <tr><td colspan="2" class="p-3 text-gray-500 text-center">No tent types listed.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endblock %}
```

Create `website/templates/website/contact.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Contact — Tent & Print{% endblock %}
{% block content %}
<div class="max-w-2xl mx-auto">
    <h1 class="text-3xl font-bold text-gray-900 mb-6">Contact Us</h1>
    <div class="bg-white rounded-lg shadow-sm p-6 mb-8">
        <p class="text-gray-700 mb-2"><strong>Phone:</strong> (63) 917-123-4567</p>
        <p class="text-gray-700 mb-2"><strong>Facebook:</strong> Tent &amp; Print Services</p>
    </div>
    <h2 class="text-xl font-semibold text-gray-800 mb-4">Send an Inquiry</h2>
    {% if not request.user.is_authenticated %}
    <p class="text-sm text-gray-500 mb-4">
        <a href="{% url 'socialaccount_signup' %}" class="text-blue-600 hover:underline">Sign in with Google</a>
        to track your inquiry after submission.
    </p>
    {% endif %}
    <form method="post" action="{% url 'website:inquiry_submit' %}" class="bg-white rounded-lg shadow-sm p-6 space-y-4">
        {% csrf_token %}
        <input type="text" name="website_url" style="display:none" tabindex="-1" autocomplete="off">
        {% for field in form %}
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">{{ field.label }}</label>
            {{ field }}
            {% if field.errors %}<p class="text-red-500 text-xs mt-1">{{ field.errors.0 }}</p>{% endif %}
        </div>
        {% endfor %}
        <button type="submit" class="w-full bg-blue-600 text-white py-2 px-4 rounded-lg hover:bg-blue-700">Send Inquiry</button>
    </form>
</div>
{% endblock %}
```

Create `website/templates/website/contact_thanks.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Thank You — Tent & Print{% endblock %}
{% block content %}
<div class="text-center py-16">
    <h1 class="text-3xl font-bold text-gray-900 mb-4">Thank you!</h1>
    <p class="text-gray-600 mb-6">Your inquiry has been received. We'll get back to you soon.</p>
    <a href="{% url 'website:landing' %}" class="text-blue-600 hover:underline">Back to home</a>
</div>
{% endblock %}
```

- [ ] **Step 6: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_views_public -v 2
```
Expected: 11 tests pass.

- [ ] **Step 7: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 162 + 11 = 173 tests pass.

- [ ] **Step 8: Commit**

```powershell
git add website/urls.py website/views.py website/tests/test_views_public.py website/templates/
git commit -m "feat(website): add public pages — landing, services, contact"
```

---

## Task 4: Inquiry Form + Submission Tests

**Files:**
- Create: `website/forms.py`
- Modify: `website/tests/test_views_public.py` (append submission tests)

- [ ] **Step 1: Write failing submission tests**

Append to `website/tests/test_views_public.py`:

```python
from decimal import Decimal
from django.test import TestCase, override_settings
from django.urls import reverse

from website.models import Inquiry, InquiryMessage


@override_settings(RATELIMIT_ENABLE=False)
class InquirySubmitViewTest(TestCase):
    def setUp(self):
        self.url = reverse('website:inquiry_submit')
        self.valid_data = {
            'name': 'Test Visitor',
            'phone': '09171234567',
            'email': 'visitor@test.com',
            'service_interested': 'rental',
            'message': 'I need 3 tents for Saturday.',
        }

    def test_get_redirects_to_contact(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('website:contact'))

    def test_valid_post_creates_inquiry(self):
        response = self.client.post(self.url, self.valid_data)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 1)
        inq = Inquiry.objects.first()
        self.assertEqual(inq.name, 'Test Visitor')
        self.assertEqual(inq.status, Inquiry.Status.NEW)

    def test_valid_post_creates_inquiry_message(self):
        self.client.post(self.url, self.valid_data)
        inq = Inquiry.objects.first()
        self.assertEqual(inq.messages.count(), 1)
        msg = inq.messages.first()
        self.assertEqual(msg.sender, InquiryMessage.Sender.CUSTOMER)
        self.assertIsNone(msg.author)
        self.assertIn('3 tents', msg.body)

    def test_honeypot_filled_discards_silently(self):
        data = dict(self.valid_data, website_url='http://spam.com')
        response = self.client.post(self.url, data)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 0)  # no inquiry created

    def test_invalid_form_rerenders_contact(self):
        bad_data = dict(self.valid_data, name='', phone='')
        response = self.client.post(self.url, bad_data)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/contact.html')

    def test_rate_limit_returns_429(self):
        from django.core.cache import cache
        cache.clear()
        with self.settings(RATELIMIT_ENABLE=True):
            for _ in range(5):
                self.client.post(self.url, self.valid_data)
            response = self.client.post(self.url, self.valid_data)
            self.assertEqual(response.status_code, 429)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_views_public.InquirySubmitViewTest -v 2
```
Expected: `ImportError` or form validation error — `InquiryForm` not defined yet.

- [ ] **Step 3: Create `website/forms.py`**

```python
from django import forms

from .models import Inquiry


class InquiryForm(forms.ModelForm):
    class Meta:
        model  = Inquiry
        fields = ['name', 'phone', 'email', 'service_interested', 'message']
        widgets = {
            'name':               forms.TextInput(attrs={'class': 'w-full border rounded px-3 py-2'}),
            'phone':              forms.TextInput(attrs={'class': 'w-full border rounded px-3 py-2'}),
            'email':              forms.EmailInput(attrs={'class': 'w-full border rounded px-3 py-2'}),
            'service_interested': forms.Select(attrs={'class': 'w-full border rounded px-3 py-2'}),
            'message':            forms.Textarea(attrs={'class': 'w-full border rounded px-3 py-2', 'rows': 4}),
        }
```

- [ ] **Step 4: Add rate limiting to `inquiry_submit` in `website/views.py`**

Replace the `inquiry_submit` function with a version that uses `@ratelimit`:

```python
from django_ratelimit.decorators import ratelimit as _ratelimit


@_ratelimit(key='ip', rate='5/h', method='POST', block=False)
def inquiry_submit(request):
    """POST handler with honeypot + rate limiting. GET redirects to /contact/."""
    if request.method != 'POST':
        return redirect('website:contact')
    if getattr(request, 'limited', False):
        from django.http import HttpResponse
        return HttpResponse('Too many requests. Please try again later.', status=429)
    from .forms import InquiryForm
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
        from .services import send_inquiry_notification
        send_inquiry_notification(inquiry)
        from core.models import ActivityLog
        ActivityLog.objects.create(
            action='inquiry_submitted',
            target_type='Inquiry',
            target_id=inquiry.pk,
        )
        return redirect('website:contact_thanks')
    return render(request, 'website/contact.html', {'form': form})
```

(The non-rate-limited stub from Task 3 Step 4 is fully replaced by this version.)

- [ ] **Step 5: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_views_public -v 2
```
Expected: all 17 tests pass (11 from Task 3 + 6 from this task).

- [ ] **Step 6: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 173 + 6 = 179 tests pass.

- [ ] **Step 7: Commit**

```powershell
git add website/forms.py website/views.py website/tests/test_views_public.py
git commit -m "feat(website): add InquiryForm and rate-limited submission view"
```

---

## Task 5: Email Services + Templates

**Files:**
- Create: `website/services.py`
- Create: `website/templates/website/email/inquiry_notification.txt`
- Create: `website/templates/website/email/inquiry_reminder.txt`
- Create: `website/tests/test_services.py`

- [ ] **Step 1: Write failing tests**

Create `website/tests/test_services.py`:

```python
from django.core import mail
from django.test import TestCase

from core.models import User
from website.models import Inquiry
from website.services import send_inquiry_notification, send_reminder_email


def _make_inquiry(**kwargs):
    defaults = dict(
        name='Test Customer',
        phone='09171234567',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='I need tents.',
    )
    defaults.update(kwargs)
    return Inquiry.objects.create(**defaults)


class SendInquiryNotificationTest(TestCase):
    def setUp(self):
        User.objects.create_user(
            username='admin1', password='x', role='admin', email='admin@biz.com'
        )
        User.objects.create_user(
            username='staff1', password='x', role='staff', email='staff@biz.com'
        )
        # customer — should NOT receive notification
        User.objects.create_user(
            username='cust1', password='x', role='customer', email='cust@test.com'
        )

    def test_sends_to_admin_and_staff(self):
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('admin@biz.com', mail.outbox[0].recipients())
        self.assertIn('staff@biz.com', mail.outbox[0].recipients())

    def test_excludes_customer_email(self):
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        self.assertNotIn('cust@test.com', mail.outbox[0].recipients())

    def test_skips_empty_email_addresses(self):
        User.objects.create_user(
            username='noemail', password='x', role='staff', email=''
        )
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        # should still send — just not to the empty-email staff member
        self.assertEqual(len(mail.outbox), 1)

    def test_no_send_when_no_recipients(self):
        User.objects.filter(role__in=['admin', 'staff']).update(email='')
        inq = _make_inquiry()
        send_inquiry_notification(inq)
        self.assertEqual(len(mail.outbox), 0)

    def test_subject_contains_inquiry_name(self):
        inq = _make_inquiry(name='Maria Santos')
        send_inquiry_notification(inq)
        self.assertIn('Maria Santos', mail.outbox[0].subject)


class SendReminderEmailTest(TestCase):
    def setUp(self):
        User.objects.create_user(
            username='staff2', password='x', role='staff', email='staff2@biz.com'
        )

    def test_sends_reminder(self):
        inq = _make_inquiry()
        send_reminder_email(inq)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('staff2@biz.com', mail.outbox[0].recipients())

    def test_subject_contains_reminder(self):
        inq = _make_inquiry(name='Pedro Cruz')
        send_reminder_email(inq)
        self.assertIn('Pedro Cruz', mail.outbox[0].subject)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_services -v 2
```
Expected: `ImportError` — `website.services` does not exist yet.

- [ ] **Step 3: Create `website/services.py`**

```python
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from core.models import User


def _staff_recipients():
    """Return non-empty email addresses for all admin and staff users."""
    return list(
        User.objects.filter(role__in=['admin', 'staff'])
        .exclude(email='')
        .values_list('email', flat=True)
    )


def send_inquiry_notification(inquiry):
    """Email all staff/admin with a non-empty email when a new inquiry arrives."""
    recipients = _staff_recipients()
    if not recipients:
        return
    send_mail(
        subject=f"New inquiry from {inquiry.name} — {inquiry.get_service_interested_display()}",
        message=render_to_string(
            'website/email/inquiry_notification.txt', {'inquiry': inquiry}
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipients,
        fail_silently=True,
    )


def send_reminder_email(inquiry):
    """Email all staff/admin a reminder about an unanswered inquiry."""
    recipients = _staff_recipients()
    if not recipients:
        return
    send_mail(
        subject=f"Reminder: unanswered inquiry from {inquiry.name}",
        message=render_to_string(
            'website/email/inquiry_reminder.txt', {'inquiry': inquiry}
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipients,
        fail_silently=True,
    )
```

- [ ] **Step 4: Create email templates**

Create `website/templates/website/email/inquiry_notification.txt`:

```
New inquiry received — please respond soon.

Name:    {{ inquiry.name }}
Phone:   {{ inquiry.phone }}
Email:   {{ inquiry.email }}
Service: {{ inquiry.get_service_interested_display }}
Date:    {{ inquiry.created_at }}

Message:
{{ inquiry.message }}

---
Staff portal: http://localhost:8000/inquiries/{{ inquiry.pk }}/
```

Create `website/templates/website/email/inquiry_reminder.txt`:

```
Reminder: an inquiry from {{ inquiry.name }} has not been responded to yet.

Name:    {{ inquiry.name }}
Phone:   {{ inquiry.phone }}
Email:   {{ inquiry.email }}
Service: {{ inquiry.get_service_interested_display }}
Submitted: {{ inquiry.created_at }}

Message:
{{ inquiry.message }}

---
Staff portal: http://localhost:8000/inquiries/{{ inquiry.pk }}/
```

- [ ] **Step 5: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_services -v 2
```
Expected: 7 tests pass.

- [ ] **Step 6: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 179 + 7 = 186 tests pass.

- [ ] **Step 7: Commit**

```powershell
git add website/services.py website/templates/website/email/ website/tests/test_services.py
git commit -m "feat(website): add email notification and reminder services"
```

---

## Task 6: Staff Inquiry Management Views + Tests

**Files:**
- Create: `website/tests/test_views_staff.py`
- Create: `website/templates/website/inquiry_list.html`
- Create: `website/templates/website/inquiry_detail.html`

(Views already written in Task 3 Step 4.)

- [ ] **Step 1: Write failing staff tests**

Create `website/tests/test_views_staff.py`:

```python
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Customer, User
from website.models import Inquiry, InquiryMessage


def _make_staff(**kw):
    defaults = dict(username='staff_user', password='pass', role='staff')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_admin(**kw):
    defaults = dict(username='admin_user', password='pass', role='admin')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_customer(**kw):
    defaults = dict(username='cust_user', password='pass', role='customer')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_inquiry(**kw):
    defaults = dict(
        name='Test', phone='0917',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='Need tents.',
    )
    defaults.update(kw)
    return Inquiry.objects.create(**defaults)


class InquiryListViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.customer = _make_customer()
        self.url = reverse('website:inquiry_list')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_customer_gets_403(self):
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_staff_can_view(self):
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_list.html')

    def test_status_filter(self):
        _make_inquiry(status=Inquiry.Status.NEW)
        _make_inquiry(status=Inquiry.Status.CLOSED)
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url + '?status=closed')
        self.assertEqual(response.context['inquiries'].count(), 1)

    def test_default_shows_new_and_contacted(self):
        _make_inquiry(status=Inquiry.Status.NEW)
        _make_inquiry(status=Inquiry.Status.CONTACTED)
        _make_inquiry(status=Inquiry.Status.CLOSED)
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(self.url)
        self.assertEqual(response.context['inquiries'].count(), 2)


class InquiryDetailViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.inquiry = _make_inquiry()

    def test_staff_can_view_detail(self):
        self.client.login(username='staff_user', password='pass')
        response = self.client.get(reverse('website:inquiry_detail', args=[self.inquiry.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_detail.html')


class InquiryReplyViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.inquiry = _make_inquiry()
        self.url = reverse('website:inquiry_reply', args=[self.inquiry.pk])

    def test_staff_reply_creates_message(self):
        self.client.login(username='staff_user', password='pass')
        self.client.post(self.url, {'body': 'We can help.'})
        self.assertEqual(self.inquiry.messages.count(), 1)
        msg = self.inquiry.messages.first()
        self.assertEqual(msg.sender, InquiryMessage.Sender.STAFF)
        self.assertEqual(msg.author, self.staff)

    def test_reply_advances_status_from_new_to_contacted(self):
        self.client.login(username='staff_user', password='pass')
        self.client.post(self.url, {'body': 'Hello!'})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONTACTED)
        self.assertEqual(self.inquiry.handled_by, self.staff)
        self.assertIsNotNone(self.inquiry.handled_at)

    def test_reply_does_not_re_advance_if_already_contacted(self):
        self.inquiry.status = Inquiry.Status.CONTACTED
        self.inquiry.save()
        self.client.login(username='staff_user', password='pass')
        self.client.post(self.url, {'body': 'Follow up.'})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONTACTED)


class InquiryStatusViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.inquiry = _make_inquiry()

    def test_status_update(self):
        self.client.login(username='staff_user', password='pass')
        url = reverse('website:inquiry_status', args=[self.inquiry.pk])
        self.client.post(url, {'new_status': 'closed'})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CLOSED)


class InquiryConvertViewTest(TestCase):
    def setUp(self):
        self.staff = _make_staff()
        self.inquiry = _make_inquiry(name='Pedro Reyes', phone='09181234567')

    def test_convert_creates_customer_if_not_exists(self):
        self.client.login(username='staff_user', password='pass')
        url = reverse('website:inquiry_convert', args=[self.inquiry.pk])
        self.client.post(url)
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, Inquiry.Status.CONVERTED)
        self.assertIsNotNone(self.inquiry.customer)
        customer = Customer.objects.get(phone='09181234567')
        self.assertEqual(customer.name, 'Pedro Reyes')

    def test_convert_links_existing_customer(self):
        existing = Customer.objects.create(name='Pedro Reyes', phone='09181234567')
        self.client.login(username='staff_user', password='pass')
        url = reverse('website:inquiry_convert', args=[self.inquiry.pk])
        self.client.post(url)
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.customer, existing)
        self.assertEqual(Customer.objects.filter(phone='09181234567').count(), 1)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_views_staff -v 2
```
Expected: failures because `inquiry_list.html` and `inquiry_detail.html` templates don't exist yet.

- [ ] **Step 3: Create staff templates**

Create `website/templates/website/inquiry_list.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Inquiries{% endblock %}
{% block content %}
<div class="flex justify-between items-center mb-6">
    <h1 class="text-2xl font-bold text-gray-900">Inquiries <span class="text-sm font-normal text-red-600">({{ new_count }} new)</span></h1>
</div>
<div class="flex gap-2 mb-4 text-sm">
    <a href="?status=" class="px-3 py-1 rounded bg-gray-200 text-gray-700 hover:bg-gray-300">All Open</a>
    {% for val, label in inquiry.Status.choices %}
    <a href="?status={{ val }}" class="px-3 py-1 rounded bg-gray-200 text-gray-700 hover:bg-gray-300">{{ label }}</a>
    {% endfor %}
</div>
<div class="bg-white rounded-lg shadow-sm overflow-hidden">
    <table class="w-full text-sm">
        <thead class="bg-gray-50">
            <tr>
                <th class="text-left p-3 text-gray-600">Name</th>
                <th class="text-left p-3 text-gray-600">Service</th>
                <th class="text-left p-3 text-gray-600">Status</th>
                <th class="text-left p-3 text-gray-600">Date</th>
            </tr>
        </thead>
        <tbody>
            {% for inq in inquiries %}
            <tr class="border-t border-gray-100 {% if inq.status == 'new' %}bg-yellow-50{% endif %}">
                <td class="p-3"><a href="{% url 'website:inquiry_detail' inq.pk %}" class="text-blue-600 hover:underline">{{ inq.name }}</a></td>
                <td class="p-3 text-gray-600">{{ inq.get_service_interested_display }}</td>
                <td class="p-3 text-gray-600">{{ inq.get_status_display }}</td>
                <td class="p-3 text-gray-500">{{ inq.created_at|date:"M j, H:i" }}</td>
            </tr>
            {% empty %}
            <tr><td colspan="4" class="p-4 text-gray-400 text-center">No inquiries found.</td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
```

Create `website/templates/website/inquiry_detail.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Inquiry #{{ inquiry.pk }}{% endblock %}
{% block content %}
<div class="max-w-3xl mx-auto">
    <div class="bg-white rounded-lg shadow-sm p-6 mb-6">
        <h1 class="text-xl font-bold text-gray-900 mb-4">Inquiry #{{ inquiry.pk }} — {{ inquiry.name }}</h1>
        <dl class="grid grid-cols-2 gap-2 text-sm">
            <dt class="text-gray-500">Phone</dt><dd>{{ inquiry.phone }}</dd>
            <dt class="text-gray-500">Email</dt><dd>{{ inquiry.email|default:"—" }}</dd>
            <dt class="text-gray-500">Service</dt><dd>{{ inquiry.get_service_interested_display }}</dd>
            <dt class="text-gray-500">Status</dt><dd>{{ inquiry.get_status_display }}</dd>
            <dt class="text-gray-500">Submitted</dt><dd>{{ inquiry.created_at }}</dd>
        </dl>
        <div class="mt-4 flex gap-2">
            <form method="post" action="{% url 'website:inquiry_status' inquiry.pk %}">
                {% csrf_token %}
                <select name="new_status" class="border rounded px-2 py-1 text-sm">
                    {% for val, label in inquiry.Status.choices %}<option value="{{ val }}" {% if val == inquiry.status %}selected{% endif %}>{{ label }}</option>{% endfor %}
                </select>
                <button type="submit" class="ml-2 bg-gray-200 px-3 py-1 rounded text-sm hover:bg-gray-300">Update status</button>
            </form>
            <form method="post" action="{% url 'website:inquiry_convert' inquiry.pk %}">
                {% csrf_token %}
                <button type="submit" class="bg-green-600 text-white px-3 py-1 rounded text-sm hover:bg-green-700">Convert to Customer</button>
            </form>
        </div>
    </div>
    <div class="space-y-3 mb-6">
        {% for msg in messages %}
        <div class="bg-white rounded-lg shadow-sm p-4 {% if msg.sender == 'staff' %}border-l-4 border-blue-400{% endif %}">
            <div class="flex justify-between text-xs text-gray-500 mb-1">
                <span>{{ msg.get_sender_display }}{% if msg.author %} — {{ msg.author.username }}{% endif %}</span>
                <span>{{ msg.created_at|date:"M j, H:i" }}</span>
            </div>
            <p class="text-gray-800 text-sm">{{ msg.body }}</p>
        </div>
        {% endfor %}
    </div>
    <div class="bg-white rounded-lg shadow-sm p-6">
        <h2 class="font-semibold text-gray-800 mb-3">Reply</h2>
        <form method="post" action="{% url 'website:inquiry_reply' inquiry.pk %}">
            {% csrf_token %}
            <textarea name="body" rows="3" class="w-full border rounded px-3 py-2 text-sm mb-3" placeholder="Type your reply..."></textarea>
            <button type="submit" class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">Send Reply</button>
        </form>
    </div>
</div>
{% endblock %}
```

- [ ] **Step 4: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_views_staff -v 2
```
Expected: 13 tests pass.

- [ ] **Step 5: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 186 + 13 = 199 tests pass.

- [ ] **Step 6: Commit**

```powershell
git add website/tests/test_views_staff.py website/templates/website/inquiry_list.html website/templates/website/inquiry_detail.html
git commit -m "feat(website): add staff inquiry management views and templates"
```

---

## Task 7: Customer Inquiry History

**Files:**
- Create: `website/tests/test_views_customer.py`
- Create: `website/templates/website/inquiry_mine.html`
- Create: `website/templates/website/inquiry_mine_detail.html`

(Views already written in Task 3 Step 4.)

- [ ] **Step 1: Write failing customer tests**

Create `website/tests/test_views_customer.py`:

```python
from django.test import TestCase
from django.urls import reverse

from core.models import Customer, User
from website.models import Inquiry


def _make_customer_with_profile(**kw):
    user = User.objects.create_user(
        username=kw.get('username', 'cust'), password='pass', role='customer'
    )
    customer = Customer.objects.create(
        name=kw.get('name', 'Test Customer'),
        phone=kw.get('phone', '0917'),
        account=user,
    )
    return user, customer


def _make_inquiry(customer, **kw):
    defaults = dict(
        name=customer.name, phone=customer.phone,
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='Test', customer=customer,
    )
    defaults.update(kw)
    return Inquiry.objects.create(**defaults)


class InquiryMineViewTest(TestCase):
    def setUp(self):
        self.user, self.customer = _make_customer_with_profile()
        self.other_user, self.other_customer = _make_customer_with_profile(
            username='other', phone='0918'
        )
        self.mine_url = reverse('website:inquiry_mine')

    def test_redirect_if_not_authenticated(self):
        response = self.client.get(self.mine_url)
        self.assertRedirects(response, f'/accounts/login/?next={self.mine_url}')

    def test_staff_gets_403(self):
        staff = User.objects.create_user(username='s', password='p', role='staff')
        self.client.login(username='s', password='p')
        response = self.client.get(self.mine_url)
        self.assertEqual(response.status_code, 403)

    def test_customer_sees_own_inquiries_only(self):
        _make_inquiry(self.customer)
        _make_inquiry(self.other_customer)
        self.client.login(username='cust', password='pass')
        response = self.client.get(self.mine_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_mine.html')
        self.assertEqual(response.context['inquiries'].count(), 1)

    def test_empty_when_no_inquiries(self):
        self.client.login(username='cust', password='pass')
        response = self.client.get(self.mine_url)
        self.assertEqual(response.context['inquiries'].count(), 0)


class InquiryMineDetailViewTest(TestCase):
    def setUp(self):
        self.user, self.customer = _make_customer_with_profile()
        self.other_user, self.other_customer = _make_customer_with_profile(
            username='other2', phone='0919'
        )
        self.inquiry = _make_inquiry(self.customer)

    def test_customer_can_view_own_inquiry(self):
        self.client.login(username='cust', password='pass')
        url = reverse('website:inquiry_mine_detail', args=[self.inquiry.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/inquiry_mine_detail.html')

    def test_customer_cannot_view_others_inquiry(self):
        other_inquiry = _make_inquiry(self.other_customer)
        self.client.login(username='cust', password='pass')
        url = reverse('website:inquiry_mine_detail', args=[other_inquiry.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_views_customer -v 2
```
Expected: `TemplateDoesNotExist` for `website/inquiry_mine.html`.

- [ ] **Step 3: Create customer templates**

Create `website/templates/website/inquiry_mine.html`:

```html
{% extends 'website/base.html' %}
{% block title %}My Inquiries{% endblock %}
{% block content %}
<h1 class="text-2xl font-bold text-gray-900 mb-6">My Inquiries</h1>
<div class="bg-white rounded-lg shadow-sm overflow-hidden">
    <table class="w-full text-sm">
        <thead class="bg-gray-50">
            <tr>
                <th class="text-left p-3 text-gray-600">Service</th>
                <th class="text-left p-3 text-gray-600">Status</th>
                <th class="text-left p-3 text-gray-600">Date</th>
            </tr>
        </thead>
        <tbody>
            {% for inq in inquiries %}
            <tr class="border-t border-gray-100">
                <td class="p-3"><a href="{% url 'website:inquiry_mine_detail' inq.pk %}" class="text-blue-600 hover:underline">{{ inq.get_service_interested_display }}</a></td>
                <td class="p-3 text-gray-600">{{ inq.get_status_display }}</td>
                <td class="p-3 text-gray-500">{{ inq.created_at|date:"M j, Y" }}</td>
            </tr>
            {% empty %}
            <tr><td colspan="3" class="p-4 text-gray-400 text-center">No inquiries yet. <a href="{% url 'website:contact' %}" class="text-blue-600">Send one?</a></td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
```

Create `website/templates/website/inquiry_mine_detail.html`:

```html
{% extends 'website/base.html' %}
{% block title %}Inquiry #{{ inquiry.pk }}{% endblock %}
{% block content %}
<div class="max-w-3xl mx-auto">
    <h1 class="text-xl font-bold text-gray-900 mb-4">Inquiry — {{ inquiry.get_service_interested_display }}</h1>
    <p class="text-sm text-gray-500 mb-6">Submitted {{ inquiry.created_at }} · Status: <strong>{{ inquiry.get_status_display }}</strong></p>
    <div class="space-y-3">
        {% for msg in messages %}
        <div class="bg-white rounded-lg shadow-sm p-4 {% if msg.sender == 'staff' %}border-l-4 border-blue-400{% endif %}">
            <div class="flex justify-between text-xs text-gray-500 mb-1">
                <span>{{ msg.get_sender_display }}</span>
                <span>{{ msg.created_at|date:"M j, H:i" }}</span>
            </div>
            <p class="text-gray-800 text-sm">{{ msg.body }}</p>
        </div>
        {% endfor %}
    </div>
    <div class="mt-6">
        <a href="{% url 'website:inquiry_mine' %}" class="text-blue-600 hover:underline text-sm">← Back to my inquiries</a>
    </div>
</div>
{% endblock %}
```

- [ ] **Step 4: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_views_customer -v 2
```
Expected: 6 tests pass.

- [ ] **Step 5: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 199 + 6 = 205 tests pass.

- [ ] **Step 6: Commit**

```powershell
git add website/tests/test_views_customer.py website/templates/website/inquiry_mine.html website/templates/website/inquiry_mine_detail.html
git commit -m "feat(website): add customer inquiry history views and templates"
```

---

## Task 8: CustomerSocialAccountAdapter

**Files:**
- Create: `website/adapters.py`
- Create: `website/tests/test_adapters.py`

(Settings already updated in Task 2 with `SOCIALACCOUNT_ADAPTER`.)

- [ ] **Step 1: Write failing adapter tests**

Create `website/tests/test_adapters.py`:

```python
from unittest.mock import MagicMock, patch

from django.test import TestCase

from core.models import Customer, User
from website.adapters import CustomerSocialAccountAdapter


def _make_sociallogin(name, email):
    account = MagicMock()
    account.extra_data = {'name': name, 'email': email}
    sl = MagicMock()
    sl.account = account
    return sl


class CustomerSocialAccountAdapterTest(TestCase):
    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_sets_role_customer(self, mock_super):
        user = User.objects.create_user(username='g_user', password='!', email='g@t.com')
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('G User', 'g@t.com'))
        user.refresh_from_db()
        self.assertEqual(user.role, 'customer')

    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_creates_customer_record(self, mock_super):
        user = User.objects.create_user(username='g_user2', password='!', email='g2@t.com')
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('Google User', 'g2@t.com'))
        customer = Customer.objects.get(account=user)
        self.assertEqual(customer.name, 'Google User')
        self.assertEqual(customer.email, 'g2@t.com')

    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_links_existing_customer_by_account(self, mock_super):
        user = User.objects.create_user(username='existing_g', password='!', email='ex@t.com')
        existing_customer = Customer.objects.create(name='Existing', phone='0917', account=user)
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('Existing Updated', 'ex@t.com'))
        # Should update name, not create a second Customer
        self.assertEqual(Customer.objects.filter(account=user).count(), 1)
        existing_customer.refresh_from_db()
        self.assertEqual(existing_customer.name, 'Existing Updated')

    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_no_duplicate_customer_on_repeat_login(self, mock_super):
        user = User.objects.create_user(username='repeat_g', password='!', email='rep@t.com')
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('Repeat User', 'rep@t.com'))
        adapter.save_user(MagicMock(), _make_sociallogin('Repeat User', 'rep@t.com'))
        self.assertEqual(Customer.objects.filter(account=user).count(), 1)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_adapters -v 2
```
Expected: `ImportError` — `website.adapters` does not exist yet.

- [ ] **Step 3: Create `website/adapters.py`**

```python
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from core.models import Customer


class CustomerSocialAccountAdapter(DefaultSocialAccountAdapter):
    """After Google sign-in: set role='customer', create or update linked Customer."""

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        user.role = 'customer'
        user.save(update_fields=['role'])

        extra = sociallogin.account.extra_data
        name  = extra.get('name', user.email)
        email = extra.get('email', '')

        customer, created = Customer.objects.get_or_create(
            account=user,
            defaults={'name': name, 'email': email, 'phone': ''},
        )
        if not created:
            changed = []
            if customer.name != name:
                customer.name = name
                changed.append('name')
            if customer.email != email:
                customer.email = email
                changed.append('email')
            if changed:
                customer.save(update_fields=changed)
        return user
```

- [ ] **Step 4: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_adapters -v 2
```
Expected: 4 tests pass.

- [ ] **Step 5: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 205 + 4 = 209 tests pass.

- [ ] **Step 6: Commit**

```powershell
git add website/adapters.py website/tests/test_adapters.py
git commit -m "feat(website): add CustomerSocialAccountAdapter for Google OAuth"
```

---

## Task 9: Management Command — Full Implementation

**Files:**
- Modify: `website/management/commands/send_inquiry_reminders.py`
- Create: `website/tests/test_management.py`

- [ ] **Step 1: Write failing management command tests**

Create `website/tests/test_management.py`:

```python
from datetime import timedelta

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.models import User
from website.models import Inquiry


def _make_staff_email(**kw):
    defaults = dict(username='staff_m', password='x', role='staff', email='staff@biz.com')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def _make_inquiry(**kw):
    defaults = dict(
        name='Test', phone='0917',
        service_interested=Inquiry.ServiceInterested.RENTAL,
        message='Need help.',
        status=Inquiry.Status.NEW,
    )
    defaults.update(kw)
    return Inquiry.objects.create(**defaults)


class SendInquiryRemindersCommandTest(TestCase):
    def setUp(self):
        _make_staff_email()

    def test_no_send_when_staff_available(self):
        User.objects.filter(role='staff').update(is_available=True)
        _make_inquiry()
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 0)

    def test_sends_for_new_inquiry_with_no_staff_available(self):
        _make_inquiry()
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 1)

    def test_updates_last_reminder_at(self):
        inq = _make_inquiry()
        self.assertIsNone(inq.last_reminder_at)
        call_command('send_inquiry_reminders')
        inq.refresh_from_db()
        self.assertIsNotNone(inq.last_reminder_at)

    def test_respects_minimum_interval(self):
        recent = timezone.now() - timedelta(minutes=5)
        inq = _make_inquiry(last_reminder_at=recent)
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 0)  # too soon to send again

    def test_sends_when_interval_elapsed(self):
        old = timezone.now() - timedelta(hours=2)
        _make_inquiry(last_reminder_at=old)
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 1)

    def test_does_not_send_for_contacted_inquiry(self):
        _make_inquiry(status=Inquiry.Status.CONTACTED)
        call_command('send_inquiry_reminders')
        self.assertEqual(len(mail.outbox), 0)

    def test_dry_run_does_not_send(self):
        _make_inquiry()
        call_command('send_inquiry_reminders', '--dry-run')
        self.assertEqual(len(mail.outbox), 0)

    def test_dry_run_does_not_update_last_reminder_at(self):
        inq = _make_inquiry()
        call_command('send_inquiry_reminders', '--dry-run')
        inq.refresh_from_db()
        self.assertIsNone(inq.last_reminder_at)
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test website.tests.test_management -v 2
```
Expected: multiple failures — command is still a no-op stub.

- [ ] **Step 3: Replace `website/management/commands/send_inquiry_reminders.py`**

```python
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import User
from website.models import Inquiry


class Command(BaseCommand):
    help = 'Send reminder emails for unanswered new inquiries when no staff is available.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Log what would be sent without actually sending emails.',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        if User.objects.filter(is_available=True).exists():
            self.stdout.write('Staff available — no reminders needed.')
            return

        new_inquiries = Inquiry.objects.filter(status=Inquiry.Status.NEW)
        interval = timedelta(minutes=settings.INQUIRY_REMINDER_INTERVAL_MINUTES)
        now = timezone.now()
        count = 0

        for inquiry in new_inquiries:
            should_send = (
                inquiry.last_reminder_at is None
                or now - inquiry.last_reminder_at >= interval
            )
            if not should_send:
                continue
            if dry_run:
                self.stdout.write(f'Would send reminder for inquiry #{inquiry.pk}.')
                continue
            from website.services import send_reminder_email
            send_reminder_email(inquiry)
            Inquiry.objects.filter(pk=inquiry.pk).update(last_reminder_at=now)
            count += 1

        self.stdout.write(f'Sent {count} reminder(s).')
```

- [ ] **Step 4: Run tests — expect pass**

```powershell
python manage.py test website.tests.test_management -v 2
```
Expected: 8 tests pass.

- [ ] **Step 5: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 209 + 8 = 217 tests pass.

- [ ] **Step 6: Commit**

```powershell
git add website/management/commands/send_inquiry_reminders.py website/tests/test_management.py
git commit -m "feat(website): implement send_inquiry_reminders management command"
```

---

## Task 10: Dashboard & Reports Wiring

**Files:**
- Modify: `core/reports.py`
- Modify: `core/views.py` (replace stub `report_inquiries` with full implementation)
- Modify: `core/templates/core/dashboard.html`
- Modify: `core/templates/core/base.html`
- Create: `core/templates/core/reports/inquiries.html`
- Modify: `core/tests/test_reports.py` (append `get_inquiry_funnel` tests)
- Modify: `core/tests/test_views.py` (append `InquiryReportViewTest`)

- [ ] **Step 1: Write failing report tests**

Append to `core/tests/test_reports.py`:

```python
from website.models import Inquiry


class InquiryFunnelTest(TestCase):
    def setUp(self):
        self.today = timezone.now().date()
        self.yesterday = self.today - timedelta(days=1)
        self.tomorrow = self.today + timedelta(days=1)

    def _make_inquiry(self, status):
        return Inquiry.objects.create(
            name='Test', phone='0',
            service_interested=Inquiry.ServiceInterested.GENERAL,
            message='Msg', status=status,
        )

    def test_empty_range_returns_zeros(self):
        result = reports.get_inquiry_funnel(self.today, self.today)
        self.assertEqual(result['total'], 0)
        self.assertEqual(result['conversion_rate'], Decimal('0'))

    def test_counts_by_status(self):
        self._make_inquiry(Inquiry.Status.NEW)
        self._make_inquiry(Inquiry.Status.NEW)
        self._make_inquiry(Inquiry.Status.CONTACTED)
        self._make_inquiry(Inquiry.Status.CONVERTED)
        result = reports.get_inquiry_funnel(self.today, self.today)
        self.assertEqual(result['total'], 4)
        self.assertEqual(result['counts']['new'], 2)
        self.assertEqual(result['counts']['contacted'], 1)
        self.assertEqual(result['counts']['converted'], 1)
        self.assertEqual(result['counts']['closed'], 0)

    def test_conversion_rate_calculated(self):
        self._make_inquiry(Inquiry.Status.CONVERTED)
        self._make_inquiry(Inquiry.Status.NEW)
        result = reports.get_inquiry_funnel(self.today, self.today)
        # 1 converted out of 2 total = 50%
        self.assertEqual(result['conversion_rate'], Decimal('50'))

    def test_date_range_filters_correctly(self):
        # Create inquiry "today" — should be included
        self._make_inquiry(Inquiry.Status.NEW)
        result = reports.get_inquiry_funnel(self.today, self.today)
        self.assertEqual(result['total'], 1)

    def test_dashboard_stats_includes_open_inquiries(self):
        self._make_inquiry(Inquiry.Status.NEW)
        self._make_inquiry(Inquiry.Status.NEW)
        self._make_inquiry(Inquiry.Status.CONTACTED)
        result = reports.get_dashboard_stats(self.today)
        self.assertEqual(result['open_inquiries'], 2)
```

Append to `core/tests/test_views.py`:

```python
class InquiryReportViewTest(TestCase):
    def setUp(self):
        self.admin = _make_admin()
        self.staff = _make_staff()
        self.url = reverse('core:report_inquiries')

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f'/accounts/login/?next={self.url}')

    def test_staff_gets_403(self):
        self.client.login(username='staff_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_can_view(self):
        self.client.login(username='admin_user', password='pass123')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/reports/inquiries.html')

    def test_csv_export(self):
        self.client.login(username='admin_user', password='pass123')
        today = timezone.now().date().isoformat()
        response = self.client.get(f'{self.url}?export=csv&date_from={today}&date_to={today}')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
```

- [ ] **Step 2: Run tests — expect failure**

```powershell
python manage.py test core.tests.test_reports.InquiryFunnelTest core.tests.test_views.InquiryReportViewTest -v 2
```
Expected: failures — `get_inquiry_funnel` not defined, `report_inquiries` still a stub.

- [ ] **Step 3: Update `core/reports.py`**

Add `get_inquiry_funnel` and add `open_inquiries` to `get_dashboard_stats`.

**At the top of `get_dashboard_stats`, add the import and the count (insert before `return`):**

```python
def get_dashboard_stats(today):
    """Aggregate stats for the dashboard.

    Args:
        today: a date object (pass timezone.now().date() from the caller).

    Returns a dict with:
        today_total, rental_total, printing_total,
        pending_jobs, tents_out, open_inquiries, recent_activity (list of 10)
    """
    base_qs = (
        Transaction.objects
        .filter(created_at__date=today)
        .exclude(status=Transaction.Status.VOID)
    )
    rental_total = (
        base_qs.filter(business=Transaction.Business.RENTAL)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    printing_total = (
        base_qs.filter(business=Transaction.Business.PRINTING)
        .aggregate(t=Sum('total'))['t'] or Decimal('0')
    )
    pending_jobs = PrintJob.objects.filter(
        status__in=[PrintJob.Status.PENDING, PrintJob.Status.IN_PROGRESS]
    ).count()
    tents_out = RentalOrder.objects.filter(
        status__in=[RentalOrder.Status.OUT, RentalOrder.Status.OVERDUE]
    ).count()
    recent_activity = list(
        ActivityLog.objects.select_related('user').order_by('-timestamp', '-pk')[:10]
    )
    from website.models import Inquiry
    open_inquiries = Inquiry.objects.filter(status='new').count()
    return {
        'today_total': rental_total + printing_total,
        'rental_total': rental_total,
        'printing_total': printing_total,
        'pending_jobs': pending_jobs,
        'tents_out': tents_out,
        'open_inquiries': open_inquiries,
        'recent_activity': recent_activity,
    }
```

**Append `get_inquiry_funnel` at the end of `core/reports.py`:**

```python
def get_inquiry_funnel(date_from, date_to):
    """Inquiry counts by status for a date range.

    Returns a dict with:
        counts          — dict keyed by status: {new, contacted, converted, closed}
        total           — total inquiries in range
        conversion_rate — Decimal percentage: converted / total * 100 (0 if total == 0)
    """
    from website.models import Inquiry
    qs = Inquiry.objects.filter(
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    )
    total = qs.count()
    counts = {
        status: qs.filter(status=status).count()
        for status in ['new', 'contacted', 'converted', 'closed']
    }
    converted = counts['converted']
    conversion_rate = (
        Decimal(converted) / Decimal(total) * 100
        if total > 0 else Decimal('0')
    )
    return {'counts': counts, 'total': total, 'conversion_rate': conversion_rate}
```

- [ ] **Step 4: Replace the stub `report_inquiries` in `core/views.py`**

Find and replace the stub added in Task 2:

```python
@admin_required
def report_inquiries(request):
    date_from, date_to = _parse_date_range(request)
    data = reports.get_inquiry_funnel(date_from, date_to)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="inquiry_funnel.csv"'
        w = csv.writer(response)
        w.writerow(['Status', 'Count'])
        for status, count in data['counts'].items():
            w.writerow([status, count])
        w.writerow(['Total', data['total']])
        w.writerow(['Conversion Rate (%)', data['conversion_rate']])
        return response
    return render(request, 'core/reports/inquiries.html', {
        'data': data, 'date_from': date_from, 'date_to': date_to,
    })
```

- [ ] **Step 5: Update `core/templates/core/dashboard.html`**

Replace the placeholder Open Inquiries tile (lines 30-33):

```html
    <div class="bg-white rounded-lg shadow-sm p-4 col-span-1 md:col-span-3">
        <p class="text-xs text-gray-500 uppercase tracking-wide">Open Inquiries</p>
        <p class="text-2xl font-bold text-purple-600 mt-1">
            <a href="/inquiries/?status=new" class="hover:underline">{{ stats.open_inquiries }}</a>
        </p>
    </div>
```

- [ ] **Step 6: Update `core/templates/core/base.html`**

Add Inquiries nav link after the Tents link:

```html
<a href="{% url 'core:report_tents' %}" class="text-gray-600 hover:text-blue-600">Tents</a>
<a href="{% url 'core:report_inquiries' %}" class="text-gray-600 hover:text-blue-600">Inquiries</a>
```

- [ ] **Step 7: Create `core/templates/core/reports/inquiries.html`**

```html
{% extends 'core/base.html' %}
{% block title %}Inquiry Funnel Report{% endblock %}
{% block content %}
<h1 class="text-2xl font-bold text-gray-800 mb-6">Inquiry Funnel Report</h1>

<form class="flex gap-3 items-center mb-6 text-sm" method="get">
    <label class="text-gray-600">From <input type="date" name="date_from" value="{{ date_from|date:'Y-m-d' }}" class="border rounded px-2 py-1 ml-1"></label>
    <label class="text-gray-600">To <input type="date" name="date_to" value="{{ date_to|date:'Y-m-d' }}" class="border rounded px-2 py-1 ml-1"></label>
    <button type="submit" class="bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700">Filter</button>
    <a href="?date_from={{ date_from|date:'Y-m-d' }}&date_to={{ date_to|date:'Y-m-d' }}&export=csv"
       class="text-blue-600 hover:underline ml-2">Export CSV</a>
</form>

<div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
    {% for status, count in data.counts.items %}
    <div class="bg-white rounded-lg shadow-sm p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide">{{ status|title }}</p>
        <p class="text-2xl font-bold text-gray-900 mt-1">{{ count }}</p>
    </div>
    {% endfor %}
</div>

<div class="bg-white rounded-lg shadow-sm p-6">
    <p class="text-gray-700">Total inquiries in range: <strong>{{ data.total }}</strong></p>
    <p class="text-gray-700 mt-1">Conversion rate: <strong>{{ data.conversion_rate|floatformat:1 }}%</strong></p>
</div>
{% endblock %}
```

- [ ] **Step 8: Update `core/tests/test_reports.py` imports**

Add `timedelta` to the datetime import at the top if not present, and add `Decimal` if not present. The existing file already has:
```python
from datetime import date, timedelta
from decimal import Decimal
```

Confirm these are present, then add the `from website.models import Inquiry` inside the new test class (already included in the test code above as a module-level import at the top of the new class).

The full import block needed at the top of `core/tests/test_reports.py` after edits:
```python
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from core import reports
from core.models import ActivityLog, Customer, Payment, Transaction, User
from printing.models import PrintJob, PrintJobItem, Service, ServiceVariant
from rentals.models import RentalLineItem, RentalOrder, TentType
from website.models import Inquiry
```

- [ ] **Step 9: Run tests — expect pass**

```powershell
python manage.py test core.tests.test_reports.InquiryFunnelTest core.tests.test_views.InquiryReportViewTest -v 2
```
Expected: 9 tests pass.

- [ ] **Step 10: Verify full suite**

```powershell
python manage.py test -v 2
```
Expected: 217 + 9 = 226 tests pass.

- [ ] **Step 11: Commit**

```powershell
git add core/reports.py core/views.py core/templates/core/ core/tests/test_reports.py core/tests/test_views.py
git commit -m "feat(core): wire open_inquiries dashboard tile and inquiry funnel report"
```

---

## Task 11: Final Phase 5 Verification

- [ ] **Step 1: Full test suite**

```powershell
python manage.py test -v 2
```
Expected: ≥226 tests pass, 0 failures, 0 errors.

- [ ] **Step 2: System check**

```powershell
python manage.py check --deploy
```
Expected: same dev-mode HTTPS/HSTS warnings as previous phases, no new errors related to Phase 5 code.

- [ ] **Step 3: Migration check**

```powershell
python manage.py showmigrations website
python manage.py migrate --check
```
Expected: website migrations applied, `--check` exits 0.

- [ ] **Step 4: Smoke-test the dev server**

```powershell
python manage.py runserver
```
Navigate to:
- `http://127.0.0.1:8000/` → landing page (public, no login)
- `http://127.0.0.1:8000/services/` → services showcase
- `http://127.0.0.1:8000/contact/` → contact page with form
- `http://127.0.0.1:8000/dashboard/` → redirects to login if not authenticated
- `http://127.0.0.1:8000/inquiries/` → staff inquiry list (login required)

- [ ] **Step 5: Verify management command**

```powershell
python manage.py send_inquiry_reminders --dry-run
```
Expected: `Staff available — no reminders needed.` (if any staff is marked available) or `Would send reminder for ...` (if no staff available and new inquiries exist).

- [ ] **Step 6: Final commit**

```powershell
git add .
git commit -m "chore: Phase 5 public website & inquiries complete"
```

---

## Self-Review: Spec Coverage Check

| Spec section | Covered? |
|---|---|
| §2 URL: `/` → website.urls, `/dashboard/` → core, `/accounts/` → auth + allauth | ✅ Task 2 |
| §3 Inquiry model (customer FK, name, phone, email, service_interested, message, status, handled_by, handled_at, last_reminder_at, created_at) | ✅ Task 1 |
| §3 InquiryMessage model (inquiry, sender, author, body, created_at) | ✅ Task 1 |
| §3 Neither model inherits TimeStampedModel | ✅ Task 1 — plain `models.Model` |
| §4 allauth: INSTALLED_APPS, middleware, AUTHENTICATION_BACKENDS | ✅ Task 2 |
| §4 `ACCOUNT_AUTHENTICATION_METHOD = 'username_email'` | ✅ Task 2 |
| §4 `SOCIALACCOUNT_ADAPTER` pointing to `website.adapters` | ✅ Task 2 |
| §4 CustomerSocialAccountAdapter: role='customer', create/update Customer | ✅ Task 8 |
| §5 Landing page with availability indicator | ✅ Task 3 |
| §5 Services showcase (active services + variants, all tent types) | ✅ Task 3 |
| §5 Contact page with InquiryForm pre-filled for logged-in customers | ✅ Task 3, 4 |
| §5 Inquiry form submission: honeypot discard, rate limit 5/h, ActivityLog | ✅ Task 4 |
| §6 `staff_required` decorator (customer → 403) | ✅ Task 3 (views.py) |
| §6 Inquiry list with status filter, default new+contacted | ✅ Task 6 |
| §6 Staff reply: advances status new→contacted, sets handled_by/handled_at | ✅ Task 6 |
| §6 Status update + ActivityLog | ✅ Task 3 (views), Task 6 (tests) |
| §6 Convert: find/create Customer, set status=converted, redirect to admin | ✅ Task 6 |
| §7 Customer `/inquiries/mine/` shows own inquiries only | ✅ Task 7 |
| §7 Customer read-only thread at `/inquiries/mine/<id>/` | ✅ Task 7 |
| §7 Guest tracking limitation — not exposed, design by intent | ✅ Contact template note |
| §8 `send_inquiry_notification` and `send_reminder_email` in `website/services.py` | ✅ Task 5 |
| §8 Email templates (notification + reminder) | ✅ Task 5 |
| §8 `send_inquiry_reminders` command: staff available → skip, interval, dry-run | ✅ Task 9 |
| §9 Dashboard `open_inquiries` tile wired | ✅ Task 10 |
| §9 `get_inquiry_funnel` in `core/reports.py` | ✅ Task 10 |
| §9 `report_inquiries` view + URL + template + CSV | ✅ Task 10 |
| §12 Security: honeypot + ratelimit on form | ✅ Task 4 |
| §12 Credentials in `.env` via `decouple.config()` | ✅ Task 2 settings |
| §12 Customer sees only their own inquiries | ✅ Task 7 |
| §12 `send_inquiry_reminders` uses `.update()` for atomic last_reminder_at | ✅ Task 9 |
