# Customer Login Interface Design

## Goal

Give public-facing customers a dedicated login/register page that is visually
distinct from the staff login at `/accounts/login/`, supports Google OAuth
sign-in, and allows email/password account creation — all while ensuring that
only admins can create staff accounts.

## Problem

The "Sign in" button in `website/base.html` links to `{% url 'account_login' %}`
which resolves to `/accounts/login/`. That URL is handled by `RoleAwareLoginView`
and served with the **"Staff sign in"** template (`templates/registration/login.html`):
username/password only, no Google button, no registration link. Customers who
follow this path see a confusing staff-branded interface.

## Architecture

Two separate authentication entry points:

| URL | Audience | View | Template base |
|---|---|---|---|
| `/accounts/login/` | Staff / Admin | `RoleAwareLoginView` (unchanged) | standalone (current) |
| `/signin/` | Customers | `CustomerLoginView` | `website/base.html` |
| `/accounts/signup/` | Customers | allauth's `SignupView` (unchanged URL, overridden template) | `website/base.html` |

All new role assignment logic lives in a `CustomerAccountAdapter` added to
`website/adapters.py`. The existing `CustomerSocialAccountAdapter` (Google OAuth)
is unchanged.

---

## Components

### 1. `CustomerLoginView` (`website/views.py`)

Subclass of `RoleAwareLoginView`. Inherits:
- `dispatch()` — redirects already-authenticated users to the right page
- `get_success_url()` → `_role_redirect()` — sends customers to `/inquiries/mine/`,
  staff/admin to `/dashboard/`

Only change: `template_name = 'website/customer_login.html'`

```python
class CustomerLoginView(RoleAwareLoginView):
    template_name = 'website/customer_login.html'
```

### 2. URL route (`website/urls.py`)

```python
path('signin/', views.CustomerLoginView.as_view(), name='customer_login'),
```

### 3. `CustomerAccountAdapter` (`website/adapters.py`)

Handles email/password signups via allauth's `/accounts/signup/`.

```python
from allauth.account.adapter import DefaultAccountAdapter

class CustomerAccountAdapter(DefaultAccountAdapter):
    def save_user(self, request, user, form, commit=True):
        """Force role='customer' on every email/password signup.

        Staff accounts are created exclusively by admins via the admin panel —
        never via the public signup form.
        """
        user = super().save_user(request, user, form, commit=False)
        user.role = 'customer'
        if commit:
            user.save()
        return user

    def get_login_redirect_url(self, request):
        from django.urls import reverse
        return reverse('website:inquiry_mine')
```

### 4. Settings (`config/settings.py`)

Two additions:

```python
ACCOUNT_ADAPTER          = 'website.adapters.CustomerAccountAdapter'
ACCOUNT_EMAIL_VERIFICATION = 'none'   # no confirmation email step
```

`ACCOUNT_EMAIL_VERIFICATION = 'none'` is appropriate for a local walk-in
business — customers register at the counter or on their phone and want
immediate access.

### 5. Customer login template (`website/templates/website/customer_login.html`)

Extends `website/base.html`. Layout:

```
┌────────────────────────────────────┐
│  A5·Services                       │
│  Customer portal                   │
│                                    │
│  [  Sign in with Google  ]         │
│                                    │
│  ─────────── or ───────────        │
│                                    │
│  Email ________________________    │
│  Password _____________________    │
│                                    │
│  [         Sign in         ]       │
│                                    │
│  Forgot password? | Register       │
└────────────────────────────────────┘
```

- Google button → `{% url 'google_login' %}` (allauth's Google provider)
- Form POSTs to `/signin/` (this view)
- "Forgot password?" → `{% url 'account_reset_password' %}`
- "Register" → `{% url 'account_signup' %}`

### 6. Customer signup template (`website/templates/account/signup.html`)

Overrides allauth's default signup template. Extends `website/base.html`.

```
┌────────────────────────────────────┐
│  A5·Services                       │
│  Create your account               │
│                                    │
│  [  Continue with Google  ]        │
│                                    │
│  ─────────── or ───────────        │
│                                    │
│  Email ________________________    │
│  Password _____________________    │
│  Confirm password ______________   │
│                                    │
│  [       Create account      ]     │
│                                    │
│  Already have an account? Sign in  │
└────────────────────────────────────┘
```

- Google button → `{% url 'google_login' %}`
- Form: allauth's `{{ form }}` with Tailwind styling
- "Sign in" → `{% url 'website:customer_login' %}`

### 7. `website/base.html` update

Change both instances of `{% url 'account_login' %}` (desktop nav line 80,
mobile nav line 55) to `{% url 'website:customer_login' %}`.

---

## Authentication Flows

### Customer — Google OAuth
1. Click "Sign in with Google" → `/accounts/google/login/`
2. allauth OAuth dance
3. `CustomerSocialAccountAdapter.save_user()` → `role='customer'`, creates
   `Customer` profile from Google data (existing, unchanged)
4. `CustomerSocialAccountAdapter.get_login_redirect_url()` → `/inquiries/mine/`

### Customer — Email/Password login
1. Visit `/signin/`, fill form, POST
2. `CustomerLoginView` validates credentials
3. `get_success_url()` → `_role_redirect()` → `/inquiries/mine/`

### Customer — Email/Password registration
1. Click "Register" → `/accounts/signup/`
2. Fill email + password, POST
3. `CustomerAccountAdapter.save_user()` → `role='customer'` set, no `Customer`
   profile created yet (handled gracefully by `inquiry_mine`'s `try/except`)
4. `CustomerAccountAdapter.get_login_redirect_url()` → `/inquiries/mine/`
5. `inquiry_mine` sees no `Customer` profile → redirects to `/contact/` with
   a prompt to submit an inquiry (already implemented)

### Staff/Admin login (unchanged)
1. Navigate directly to `/accounts/login/`
2. `RoleAwareLoginView` (staff-branded template, username/password)
3. On success → `/dashboard/`

### Already-authenticated user visits `/signin/`
- `RoleAwareLoginView.dispatch()` (inherited) → immediate redirect:
  - Customer → `/inquiries/mine/`
  - Staff/Admin → `/dashboard/`

---

## Staff Account Creation Policy

Staff and admin accounts are created **exclusively by admins** via the Django
admin panel (`/admin/`). The public signup form at `/accounts/signup/` always
produces `role='customer'` accounts — there is no role selection field, and
`CustomerAccountAdapter.save_user()` enforces this in code regardless of any
POST data tampering.

---

## Files Changed

| File | Action |
|---|---|
| `website/views.py` | Add `CustomerLoginView` (3 lines) |
| `website/urls.py` | Add `/signin/` route |
| `website/adapters.py` | Add `CustomerAccountAdapter` |
| `website/templates/website/customer_login.html` | New template |
| `website/templates/account/signup.html` | New template (allauth override) |
| `website/templates/website/base.html` | Update 2 Sign-in links |
| `config/settings.py` | Add `ACCOUNT_ADAPTER`, `ACCOUNT_EMAIL_VERIFICATION` |

No model changes. No migrations needed.

---

## Tests

New test class `CustomerLoginViewTest` in `website/tests/test_views_public.py`:

- `test_get_shows_customer_login_template` — GET `/signin/` returns 200 with
  `website/customer_login.html`
- `test_authenticated_customer_redirected_to_mine` — authenticated customer
  visiting `/signin/` redirects to `/inquiries/mine/`
- `test_authenticated_staff_redirected_to_dashboard` — staff visiting `/signin/`
  redirects to `/dashboard/`
- `test_valid_login_redirects_customer_to_mine` — POST with valid credentials
  for a customer account redirects to `/inquiries/mine/`

New test class `CustomerSignupTest` in `website/tests/test_views_public.py`:

- `test_signup_sets_role_customer` — POST to `/accounts/signup/` creates a user
  with `role='customer'`
- `test_signup_redirects_to_inquiry_mine` — after signup, user lands on
  `/inquiries/mine/`
- `test_existing_staff_cannot_be_overwritten_via_signup` — staff account
  creation via signup is impossible (the adapter enforces role='customer',
  which is a different user)
