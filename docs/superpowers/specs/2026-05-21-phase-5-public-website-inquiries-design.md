# Phase 5 — Public Website & Customer Inquiries: Design Spec

**Date:** 2026-05-21
**Phase:** 5 of 6
**Baseline tests:** 153 (after Phase 4)
**Target tests:** ~230

---

## 1. Goals

Build the public-facing half of the application:

1. A responsive public website (landing, services showcase, contact/inquiry form) requiring no login.
2. An `Inquiry` + `InquiryMessage` two-way thread system.
3. Google social login via `django-allauth` so customers can optionally sign in and track their inquiries.
4. Staff-side inquiry management (list, detail, reply, status update, convert to customer).
5. Customer-side inquiry history (logged-in customers see their own inquiries).
6. Email notifications (immediate on new inquiry) and repeat reminder management command.
7. Dashboard and reporting wired up: Open Inquiries tile + Inquiry Funnel report.

---

## 2. Architecture

### App ownership

| Concern | App |
|---|---|
| Public pages (landing, services, contact) | `website` |
| Inquiry + InquiryMessage models | `website` |
| Staff inquiry management views | `website` |
| Customer inquiry history | `website` |
| Email helpers | `website/services.py` |
| Management command | `website/management/commands/send_inquiry_reminders.py` |
| Dashboard stats (open inquiries count) | `core/reports.py` (already wired as placeholder) |
| Inquiry Funnel report | `core/reports.py` + `core/views.py` |

`website` may import from `core` (Customer, User), `printing` (Service, ServiceVariant), and `rentals` (TentType). The reverse is forbidden. `rentals` and `printing` remain untouched.

### URL structure

```
config/urls.py
  /                       → include('website.urls')
  /accounts/              → include('django.contrib.auth.urls')   # listed FIRST — handles staff login/logout
  /accounts/              → include('allauth.urls')               # listed SECOND — handles social-only routes
  /admin/                 → admin.site.urls

website/urls.py  (app_name='website')
  GET  /                          landing (about + availability indicator)
  GET  /services/                 live services showcase
  GET  /contact/                  location + contacts + inquiry form
  POST /inquiry/submit/           inquiry form handler (rate-limited)
  GET  /contact/thanks/           post-submission thank-you page
  GET  /inquiries/                staff: inquiry list        [login_required]
  GET  /inquiries/<id>/           staff: detail + reply      [login_required]
  POST /inquiries/<id>/reply/     staff: add message         [login_required]
  POST /inquiries/<id>/status/    staff: update status       [login_required]
  POST /inquiries/<id>/convert/   staff: convert to customer [login_required]
  GET  /inquiries/mine/           customer: own inquiry list [login_required, role=customer]

core/urls.py  (app_name='core')  — MODIFIED
  /dashboard/             dashboard (was /)
  /reports/sales/         (unchanged)
  /reports/products/      (unchanged)
  /reports/staff/         (unchanged)
  /reports/balances/      (unchanged)
  /reports/tents/         (unchanged)
  /reports/inquiries/     NEW — inquiry funnel report
```

`LOGIN_REDIRECT_URL = '/dashboard/'` (changed from `'/'`).

---

## 3. Data Models

### `website/models.py`

#### Inquiry

```python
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

    customer           = ForeignKey(Customer, null=True, blank=True,
                             on_delete=SET_NULL, related_name='inquiries')
    name               = CharField(max_length=200)
    phone              = CharField(max_length=20)
    email              = EmailField(blank=True)
    service_interested = CharField(max_length=10, choices=ServiceInterested.choices)
    message            = TextField()
    status             = CharField(max_length=10, choices=Status.choices,
                             default=Status.NEW)
    handled_by         = ForeignKey(User, null=True, blank=True,
                             on_delete=SET_NULL, related_name='handled_inquiries')
    handled_at         = DateTimeField(null=True, blank=True)
    last_reminder_at   = DateTimeField(null=True, blank=True)
    created_at         = DateTimeField(auto_now_add=True)
```

**Does NOT inherit `TimeStampedModel`** — no `updated_at` needed. Status transitions are captured via `handled_at`; the record is largely append-only after creation.

#### InquiryMessage

```python
class InquiryMessage(models.Model):
    class Sender(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        STAFF    = 'staff',    'Staff'

    inquiry    = ForeignKey(Inquiry, on_delete=CASCADE, related_name='messages')
    sender     = CharField(max_length=10, choices=Sender.choices)
    author     = ForeignKey(User, null=True, blank=True,
                     on_delete=SET_NULL, related_name='inquiry_messages')
    body       = TextField()
    created_at = DateTimeField(auto_now_add=True)
```

**Does NOT inherit `TimeStampedModel`** — messages are immutable once sent (no `updated_at`). Plain `models.Model` only.

### Migrations

- `website/migrations/0001_inquiry.py`
- `website/migrations/0002_inquirymessage.py`

### Admin registrations

`InquiryMessageInline` (TabularInline) inside `InquiryAdmin`. `InquiryAdmin` registers with `list_display`, `list_filter` (status, service_interested), `search_fields` (name, phone, email).

---

## 4. Allauth / Social Login

### Installation

```
pip install django-allauth
```

### `settings.py` additions

```python
INSTALLED_APPS += [
    'django.contrib.sites',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]

SITE_ID = 1  # already set

MIDDLEWARE += ['allauth.account.middleware.AccountMiddleware']

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_USERNAME_REQUIRED = False
ACCOUNT_AUTHENTICATION_METHOD = 'username_email'  # allow existing staff to log in by username
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_REQUIRED = True
LOGIN_REDIRECT_URL = '/dashboard/'
ACCOUNT_LOGOUT_REDIRECT_URL = '/'

SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'APP': {
            'client_id': config('GOOGLE_CLIENT_ID'),
            'secret':    config('GOOGLE_CLIENT_SECRET'),
            'key':       '',
        },
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online'},
    }
}
```

### `.env` additions (never committed)

```
GOOGLE_CLIENT_ID=REDACTED_CLIENT_ID
GOOGLE_CLIENT_SECRET=REDACTED_CLIENT_SECRET
```

### Customer account linking

A custom `SocialAccountAdapter` in `website/adapters.py`:

```python
class CustomerSocialAccountAdapter(DefaultSocialAccountAdapter):
    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        user.role = 'customer'
        user.save(update_fields=['role'])
        # Create or link Customer record
        extra = sociallogin.account.extra_data
        name  = extra.get('name', user.email)
        email = extra.get('email', '')
        customer, created = Customer.objects.get_or_create(
            account=user,
            defaults={'name': name, 'email': email, 'phone': ''},
        )
        if not created:
            # Update name/email in case they changed
            changed = []
            if customer.name != name:
                customer.name = name; changed.append('name')
            if customer.email != email:
                customer.email = email; changed.append('email')
            if changed:
                customer.save(update_fields=changed)
        return user
```

Registered in `settings.py`: `SOCIALACCOUNT_ADAPTER = 'website.adapters.CustomerSocialAccountAdapter'`.

After a Google sign-in, the user has `role='customer'` and a linked `Customer` record. Subsequent inquiry submissions use that `Customer`.

### `allauth` migrations

Running `migrate` after adding allauth creates its own tables (Site, SocialApp, SocialAccount, etc.). A data migration (or `post_migrate` signal) ensures `Site(id=1, domain='localhost', name='localhost')` exists in dev.

---

## 5. Public Site

### Templates

All public templates extend `website/templates/website/base.html` — entirely separate from `core/base.html` (staff nav).

Public nav: logo/business name, "Services", "Contact", and either "Sign in with Google" or the customer's name + "My Inquiries" + "Sign out".

### Landing page (`/`)

Context: `{'staff_available': User.objects.filter(is_available=True).exists()}`.

Availability indicator:
- `True` → green badge: "We're available — send us a message!"
- `False` → grey badge: "Leave a message and we'll get back to you."

Static content: brief business description, two call-to-action buttons ("View Our Services", "Send an Inquiry").

### Services showcase (`/services/`)

```python
context = {
    'printing_services': Service.objects.filter(is_active=True)
                         .prefetch_related(
                             Prefetch('variants',
                                      queryset=ServiceVariant.objects.filter(is_active=True))
                         ),
    'tent_types': TentType.objects.all().order_by('name'),
}
```

Renders two sections: Printing Services (grouped by service with variants and prices) and Tent Rentals (types with default daily rates). Prices shown live — no caching in v1.

### Contact page (`/contact/`)

Static content: address, phone, social links (Messenger button, Facebook), embedded Google Maps iframe.

Inquiry form rendered from `InquiryForm` (ModelForm). Pre-fills `name` and `email` if the visitor is a logged-in customer.

### Inquiry form submission (`POST /inquiry/submit/`)

Decorated with `@ratelimit(key='ip', rate='5/h', method='POST', block=True)`.

```
1. Check honeypot field — if filled, redirect to /contact/thanks/ silently
2. Validate InquiryForm
3. If valid:
   a. Save inquiry (customer=request.user.customer_profile if authenticated, else None)
   b. Create InquiryMessage(inquiry, sender='customer', author=None, body=form.cleaned_data['message'])
      Note: message is also stored on Inquiry.message for quick display; the InquiryMessage
      is the canonical thread entry
   c. Call send_inquiry_notification(inquiry)
   d. Log ActivityLog(action='inquiry_submitted', target_type='Inquiry', target_id=inquiry.pk)
   e. Redirect to /contact/thanks/
4. If invalid: re-render /contact/ with form errors
```

---

## 6. Staff Inquiry Management

All views require `@login_required`. Staff AND admin can access; `role='customer'` gets a 403.

A `staff_required` decorator (similar to `admin_required` in `core/views.py`) enforces this.

### Inquiry list (`GET /inquiries/`)

- Filters: `?status=new|contacted|converted|closed` (default: all open = new + contacted)
- Ordered by `created_at` desc
- Paginated at 25
- Highlights `new` rows visually
- Context: `{'inquiries': page_obj, 'status_filter': status, 'new_count': Inquiry.objects.filter(status='new').count()}`

### Inquiry detail + reply (`GET /inquiries/<id>/`)

- Shows inquiry metadata (name, phone, email, service, submitted time)
- Shows full message thread ordered by `created_at` asc
- Reply textarea at the bottom

### Add staff reply (`POST /inquiries/<id>/reply/`)

```
1. Validate body (non-empty)
2. Create InquiryMessage(sender='staff', author=request.user, body=body)
3. If inquiry.status == 'new': advance to 'contacted', set handled_by, handled_at
4. Log ActivityLog(action='inquiry_replied', target_id=inquiry.pk)
5. Redirect to GET /inquiries/<id>/
```

### Status update (`POST /inquiries/<id>/status/`)

```
1. Validate new_status in allowed choices
2. Set inquiry.status = new_status
3. If new_status != 'new' and inquiry.handled_by is None:
   set handled_by=request.user, handled_at=now
4. Log ActivityLog(action='inquiry_status_changed', detail=f'{old} → {new}')
5. Redirect to GET /inquiries/<id>/
```

### Convert to Customer (`POST /inquiries/<id>/convert/`)

```
1. Look for existing Customer with phone=inquiry.phone
2. If found: link inquiry.customer = existing_customer
3. If not found: create Customer(name=inquiry.name, phone=inquiry.phone,
                                 email=inquiry.email)
                 set inquiry.customer = new_customer
4. inquiry.status = 'converted'
5. inquiry.handled_by = request.user
6. inquiry.handled_at = now()
7. inquiry.save()
8. Log ActivityLog(action='inquiry_converted', target_type='Customer',
                   target_id=customer.pk)
9. Redirect to Django admin customer change page:
   /admin/core/customer/<id>/change/
```

---

## 7. Customer Inquiry History

`GET /inquiries/mine/` — `@login_required`, only accessible to `role='customer'`.

```python
def inquiry_mine(request):
    if request.user.role != 'customer':
        raise PermissionDenied
    customer = get_object_or_404(Customer, account=request.user)
    inquiries = customer.inquiries.order_by('-created_at')
    return render(request, 'website/inquiry_mine.html', {'inquiries': inquiries})
```

Each inquiry links to a read-only thread view (`GET /inquiries/mine/<id>/`) showing messages — customer cannot reply or change status here (replies happen via the public contact form or email).

**Guest limitation:** Guests who submit the inquiry form without signing in receive no tracking link. They cannot check inquiry status later because they have no account to authenticate with. This is by design — the contact form explicitly prompts visitors to sign in with Google if they want to track their inquiry.

---

## 8. Email & Management Command

### `website/services.py`

```python
def _staff_recipients():
    """Return list of non-empty emails for all admin and staff users."""
    return list(
        User.objects.filter(role__in=['admin', 'staff'])
        .exclude(email='')
        .values_list('email', flat=True)
    )


def send_inquiry_notification(inquiry):
    """Email all staff/admin with a non-empty email on new inquiry arrival."""
    recipients = _staff_recipients()
    if not recipients:
        return
    send_mail(
        subject=f"New inquiry from {inquiry.name} — {inquiry.get_service_interested_display()}",
        message=render_to_string('website/email/inquiry_notification.txt',
                                 {'inquiry': inquiry}),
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
        message=render_to_string('website/email/inquiry_reminder.txt',
                                 {'inquiry': inquiry}),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipients,
        fail_silently=True,
    )
```

### Management command: `send_inquiry_reminders`

Full implementation replacing the Phase 1 stub:

```
handle():
1. any_staff_available = User.objects.filter(is_available=True).exists()
2. If any_staff_available: self.stdout.write('Staff available — no reminders needed'); return
3. new_inquiries = Inquiry.objects.filter(status='new')
4. interval = timedelta(minutes=settings.INQUIRY_REMINDER_INTERVAL_MINUTES)
5. now = timezone.now()
6. count = 0
7. For each inquiry in new_inquiries:
   a. should_send = (inquiry.last_reminder_at is None or
                     now - inquiry.last_reminder_at >= interval)
   b. If not should_send: continue
   c. If --dry-run: log "Would send reminder for inquiry #{inquiry.pk}"; continue
   d. send_reminder_email(inquiry)   # same recipient list as notification
   e. Inquiry.objects.filter(pk=inquiry.pk).update(last_reminder_at=now)
   f. count += 1
8. self.stdout.write(f'Sent {count} reminder(s).')
```

`--dry-run` argument added via `add_arguments`.

### Email templates (plain text, v1)

- `website/templates/website/email/inquiry_notification.txt`
- `website/templates/website/email/inquiry_reminder.txt`

Both include: inquiry name, phone, email, service interested, message snippet, staff portal link.

---

## 9. Dashboard & Reports Wiring

### Dashboard (`core/reports.py` — `get_dashboard_stats`)

Add to existing function:
```python
open_inquiries = Inquiry.objects.filter(status='new').count()
# return dict gains: 'open_inquiries': open_inquiries
```

`dashboard.html` "Open Inquiries" tile updated from placeholder to show the live count, linking to `/inquiries/?status=new`.

### Inquiry Funnel report (`core/reports.py`)

```python
def get_inquiry_funnel(date_from, date_to):
    """Inquiry counts by status for a date range.

    Returns a dict with:
        counts     — dict keyed by status value: {new, contacted, converted, closed}
        total      — total inquiries in range
        conversion_rate — converted / total (Decimal, 0 if total == 0)
    """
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
    conversion_rate = (Decimal(converted) / Decimal(total) * 100
                       if total > 0 else Decimal('0'))
    return {'counts': counts, 'total': total, 'conversion_rate': conversion_rate}
```

New `report_inquiries` view in `core/views.py` using `@admin_required`, renders `core/templates/core/reports/inquiries.html` with date range filter and CSV export. Added to `core/urls.py` at `reports/inquiries/`. Nav link added to `core/base.html` reports section.

---

## 10. File & Folder Layout

```
D:\System_Project\
config/
├── settings.py          MODIFY — allauth settings, LOGIN_REDIRECT_URL
└── urls.py              MODIFY — wire website.urls at '/'

website/
├── adapters.py          CREATE — CustomerSocialAccountAdapter
├── admin.py             MODIFY — register Inquiry + InquiryMessage
├── forms.py             CREATE — InquiryForm (ModelForm), HoneypotField
├── models.py            MODIFY — add Inquiry, InquiryMessage
├── services.py          CREATE — send_inquiry_notification, send_reminder_email
├── urls.py              CREATE — all website URL patterns
├── views.py             MODIFY — all public + staff + customer views
├── migrations/
│   ├── 0001_inquiry.py          (generated)
│   └── 0002_inquirymessage.py   (generated)
├── management/commands/
│   └── send_inquiry_reminders.py  MODIFY — full implementation
└── templates/website/
    ├── base.html                  CREATE — public nav
    ├── landing.html               CREATE
    ├── services.html              CREATE
    ├── contact.html               CREATE — includes inquiry form
    ├── contact_thanks.html        CREATE
    ├── inquiry_list.html          CREATE — staff
    ├── inquiry_detail.html        CREATE — staff
    ├── inquiry_mine.html          CREATE — customer
    ├── inquiry_mine_detail.html   CREATE — customer read-only
    └── email/
        ├── inquiry_notification.txt  CREATE
        └── inquiry_reminder.txt      CREATE

core/
├── reports.py           MODIFY — add open_inquiries to dashboard, get_inquiry_funnel
├── views.py             MODIFY — add report_inquiries view
├── urls.py              MODIFY — dashboard/ prefix, add reports/inquiries/
└── templates/core/
    ├── dashboard.html           MODIFY — wire open_inquiries tile
    ├── base.html                MODIFY — add Inquiries report nav link
    └── reports/
        └── inquiries.html       CREATE
```

---

## 11. Testing Plan

**Target: ~230 tests** (153 baseline + ~77 new)

| Test file | Tests | What's covered |
|---|---|---|
| `website/tests/test_models.py` | ~8 | Inquiry defaults, status, `__str__`, InquiryMessage immutability |
| `website/tests/test_views_public.py` | ~12 | Public pages 200, availability indicator, showcase DB data, form GET/POST, honeypot discard, 429 rate limit |
| `website/tests/test_views_staff.py` | ~15 | Login required, staff access, customer role 403, reply auto-status, status update, convert (new customer + existing customer) |
| `website/tests/test_views_customer.py` | ~6 | Mine list shows only own inquiries, cannot see others, read-only detail |
| `website/tests/test_services.py` | ~5 | Notification email sent to staff/admin, empty email skipped, no email when no recipients |
| `website/tests/test_management.py` | ~8 | Staff available → no send, no staff + new inquiry → send, interval respected, last_reminder_at updated, dry-run no send |
| `website/tests/test_adapters.py` | ~4 | Adapter sets role=customer, creates Customer, re-links existing Customer, updates name on change |
| `core/tests/test_reports.py` (additions) | ~5 | `get_inquiry_funnel`: empty, counts by status, date range, conversion_rate |
| `core/tests/test_views.py` (additions) | ~4 | `report_inquiries`: admin-only, 200, CSV export |

**Note on allauth OAuth tests:** The social login OAuth flow (Google callback) is not tested with live credentials. `CustomerSocialAccountAdapter.save_user` is tested by constructing a mock `sociallogin` object using allauth's test utilities — no network calls.

---

## 12. Security & Constraints Checklist

- Guest form: honeypot + `django-ratelimit` at `5/h` per IP. Block returns 429.
- `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` loaded from `.env` via `decouple.config()` — never hardcoded.
- Public pages never expose internal IDs, staff usernames, or `User.pk`.
- Customer at `/inquiries/mine/` can only see their own inquiries — enforced via `customer.inquiries` queryset.
- Staff inquiry management views use `staff_required` decorator (403 for `role='customer'`).
- `send_inquiry_reminders` uses `filter(pk=inquiry.pk).update(last_reminder_at=now)` — atomic field update, no race condition on `last_reminder_at`.
- `Transaction` hard-delete rule unchanged. Inquiry records are soft-closeable (status=closed) — no delete endpoint exposed.
- Money: no monetary fields on `Inquiry` — not applicable here.
