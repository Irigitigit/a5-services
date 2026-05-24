# Customer Login Interface Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give customers a dedicated `/signin/` login page (Google OAuth + email/password + register link) using the public website's styling, completely separate from the staff login at `/accounts/login/`.

**Architecture:** `CustomerLoginView` extends allauth's `LoginView` (not Django's) so email-only accounts created during signup can authenticate by email. A `CustomerAccountAdapter` sets `role='customer'` on all email/password signups and controls post-login redirects. The staff login at `/accounts/login/` is untouched.

**Tech Stack:** Django 4.2, django-allauth 0.56+, Tailwind CSS (via CDN), existing `website/base.html` layout.

---

## Context

**Why allauth's LoginView, not Django's:**
`ACCOUNT_LOGIN_METHODS = {'username', 'email'}` means customers sign up with email only — allauth auto-generates a username they'll never know. Django's `AuthenticationForm` sends `username` to `ModelBackend`, which can't match an email string to the auto-generated username. Allauth's `LoginView` uses allauth's own form and backend, which can authenticate by email.

**URL structure (existing):**
- `/accounts/login/` → `RoleAwareLoginView` (Django's LoginView subclass, staff-branded template)
- `{% url 'account_login' %}` resolves to `/accounts/login/` — this is what the "Sign in" button currently uses
- `{% url 'account_signup' %}` resolves to `/accounts/signup/` — allauth's signup URL

**Post-login redirect chain:**
After allauth login, `allauth.account.views.LoginView` calls `get_success_url()` which internally calls `AccountAdapter.get_login_redirect_url()`. We implement this in `CustomerAccountAdapter` to return `/inquiries/mine/` (or `/dashboard/` for staff/admin who accidentally use `/signin/`).

---

## File Map

```
website/
  adapters.py          ← ADD CustomerAccountAdapter (save_user + get_login_redirect_url)
  views.py             ← ADD CustomerLoginView (extends AllauthLoginView)
  urls.py              ← ADD path('signin/', ...)
  templates/
    website/
      customer_login.html   ← NEW: customer-branded login page
    account/
      signup.html           ← NEW: allauth signup template override (customer branding)
    website/
      base.html        ← MODIFY: 2 Sign-in link URLs

config/
  settings.py          ← ADD ACCOUNT_ADAPTER, ACCOUNT_EMAIL_VERIFICATION

website/tests/
  test_views_public.py ← ADD CustomerLoginViewTest, CustomerSignupTest
```

---

## Task 1: CustomerAccountAdapter + Settings

**Files:**
- Modify: `website/adapters.py`
- Modify: `config/settings.py`
- Test: `website/tests/test_views_public.py`

The adapter does two things: (1) forces `role='customer'` on all email/password signups via `save_user()`, (2) controls the post-login redirect via `get_login_redirect_url()`.

- [ ] **Step 1: Write failing tests**

Open `website/tests/test_views_public.py`. Add at the bottom:

```python
class CustomerSignupTest(TestCase):
    """Tests for email/password signup via allauth's /accounts/signup/."""

    def setUp(self):
        self.url = reverse('account_signup')
        self.valid_data = {
            'email': 'newcust@example.com',
            'password1': 'SecurePass123!',
            'password2': 'SecurePass123!',
        }

    def test_signup_sets_role_customer(self):
        """Email/password signup always produces a customer account."""
        self.client.post(self.url, self.valid_data)
        user = User.objects.get(email='newcust@example.com')
        self.assertEqual(user.role, 'customer')

    def test_signup_redirects_to_inquiry_mine(self):
        """After signup, user lands on the inquiry history page, not /dashboard/."""
        response = self.client.post(self.url, self.valid_data)
        self.assertRedirects(
            response, reverse('website:inquiry_mine'),
            fetch_redirect_response=False,
        )
```

- [ ] **Step 2: Run to confirm tests fail**

```powershell
cd D:\System_Project
.\venv\Scripts\Activate.ps1
python manage.py test website.tests.test_views_public.CustomerSignupTest -v 2
```

Expected: `test_signup_redirects_to_inquiry_mine` FAILS — signup redirects to `/dashboard/` (the `LOGIN_REDIRECT_URL`), not `/inquiries/mine/`.
`test_signup_sets_role_customer` may pass or fail depending on the `role` field default; both need to pass reliably.

- [ ] **Step 3: Add CustomerAccountAdapter to `website/adapters.py`**

Current file has only `CustomerSocialAccountAdapter`. Add above it (after existing imports):

```python
from allauth.account.adapter import DefaultAccountAdapter


class CustomerAccountAdapter(DefaultAccountAdapter):
    """Adapter for email/password account flows (signup + login via /signin/).

    Enforces role='customer' on all new signups — staff accounts are created
    exclusively by admins via the admin panel, never via the public form.
    Also controls post-login redirect for all allauth email/password logins.
    """

    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        user.role = 'customer'
        if commit:
            user.save()
        return user

    def get_login_redirect_url(self, request):
        from django.urls import reverse
        # Staff/admin who happen to log in via /signin/ still go to /dashboard/
        if getattr(request.user, 'role', '') in ('staff', 'admin'):
            return reverse('core:dashboard')
        return reverse('website:inquiry_mine')
```

Full file after the edit:

```python
from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from core.models import Customer


class CustomerAccountAdapter(DefaultAccountAdapter):
    """Adapter for email/password account flows (signup + login via /signin/).

    Enforces role='customer' on all new signups — staff accounts are created
    exclusively by admins via the admin panel, never via the public form.
    Also controls post-login redirect for all allauth email/password logins.
    """

    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        user.role = 'customer'
        if commit:
            user.save()
        return user

    def get_login_redirect_url(self, request):
        from django.urls import reverse
        if getattr(request.user, 'role', '') in ('staff', 'admin'):
            return reverse('core:dashboard')
        return reverse('website:inquiry_mine')


class CustomerSocialAccountAdapter(DefaultSocialAccountAdapter):
    """After Google sign-in: set role='customer', create or update linked Customer."""

    def get_login_redirect_url(self, request):
        """Send customers to their inquiry history, not the staff dashboard."""
        from django.urls import reverse
        return reverse('website:inquiry_mine')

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

- [ ] **Step 4: Add settings to `config/settings.py`**

In the `# django-allauth` block (currently around line 164), add two lines after `SOCIALACCOUNT_ADAPTER`:

```python
ACCOUNT_ADAPTER          = 'website.adapters.CustomerAccountAdapter'
ACCOUNT_EMAIL_VERIFICATION = 'none'   # no confirmation email — local walk-in business
```

Full allauth block after the edit:

```python
# django-allauth
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]
ACCOUNT_LOGIN_METHODS           = {'username', 'email'}
ACCOUNT_SIGNUP_FIELDS           = ['email*', 'password1*', 'password2*']
ACCOUNT_LOGOUT_REDIRECT_URL     = '/'
ACCOUNT_ADAPTER                 = 'website.adapters.CustomerAccountAdapter'
ACCOUNT_EMAIL_VERIFICATION      = 'none'
SOCIALACCOUNT_AUTO_SIGNUP       = True
SOCIALACCOUNT_EMAIL_REQUIRED    = True
SOCIALACCOUNT_ADAPTER           = 'website.adapters.CustomerSocialAccountAdapter'
```

- [ ] **Step 5: Verify system check**

```powershell
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 6: Run the tests again — both should pass**

```powershell
python manage.py test website.tests.test_views_public.CustomerSignupTest -v 2
```

Expected: 2 tests, 0 failures.

- [ ] **Step 7: Commit**

```powershell
git add website/adapters.py config/settings.py website/tests/test_views_public.py
git commit -m "feat(website): add CustomerAccountAdapter — force role=customer on signup, redirect to inquiry_mine"
```

---

## Task 2: CustomerLoginView + URL

**Files:**
- Modify: `website/views.py`
- Modify: `website/urls.py`
- Test: `website/tests/test_views_public.py`

- [ ] **Step 1: Write failing tests**

Add to `website/tests/test_views_public.py` (after `CustomerSignupTest`):

```python
class CustomerLoginViewTest(TestCase):
    """Tests for the customer-facing login page at /signin/."""

    def setUp(self):
        self.url = reverse('website:customer_login')
        self.customer = User.objects.create_user(
            username='cust_login',
            email='cust@test.com',
            password='TestPass123!',
            role='customer',
        )
        self.staff = User.objects.create_user(
            username='staff_login',
            password='TestPass123!',
            role='staff',
        )

    def test_get_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_uses_customer_login_template(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'website/customer_login.html')

    def test_authenticated_customer_redirected_to_mine(self):
        self.client.force_login(self.customer)
        response = self.client.get(self.url)
        self.assertRedirects(
            response, reverse('website:inquiry_mine'),
            fetch_redirect_response=False,
        )

    def test_authenticated_staff_redirected_to_dashboard(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertRedirects(
            response, reverse('core:dashboard'),
            fetch_redirect_response=False,
        )

    def test_valid_login_redirects_customer_to_inquiry_mine(self):
        """Posting valid credentials to /signin/ sends customers to /inquiries/mine/."""
        response = self.client.post(self.url, {
            'login': 'cust_login',   # allauth's form field is 'login', not 'username'
            'password': 'TestPass123!',
        })
        self.assertRedirects(
            response, reverse('website:inquiry_mine'),
            fetch_redirect_response=False,
        )
```

- [ ] **Step 2: Run to confirm tests fail**

```powershell
python manage.py test website.tests.test_views_public.CustomerLoginViewTest -v 2
```

Expected: All 5 FAIL with `NoReverseMatch: Reverse for 'customer_login' not found` — the URL doesn't exist yet.

- [ ] **Step 3: Add CustomerLoginView to `website/views.py`**

At the top of `website/views.py`, the imports start with:
```python
import time
from functools import wraps
...
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
...
```

Add this import line after the existing imports (before the `# ── Decorators` comment):

```python
from allauth.account.views import LoginView as AllauthLoginView
```

Then add the view class right after the import block, before `# ── Decorators ───`:

```python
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
```

- [ ] **Step 4: Add URL to `website/urls.py`**

Current `urlpatterns` starts with:
```python
urlpatterns = [
    # Public pages
    path('',                views.landing_page,    name='landing'),
    path('services/',       views.services_page,   name='services'),
    path('contact/',        views.contact_page,    name='contact'),
    path('contact/thanks/', views.contact_thanks,  name='contact_thanks'),
```

Add the signin route as the first entry in the list:

```python
urlpatterns = [
    # Customer auth
    path('signin/', views.CustomerLoginView.as_view(), name='customer_login'),

    # Public pages
    path('',                views.landing_page,    name='landing'),
    ...
```

- [ ] **Step 5: Verify check**

```powershell
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 6: Run tests — expect 4 pass, 1 fail**

```powershell
python manage.py test website.tests.test_views_public.CustomerLoginViewTest -v 2
```

Expected results at this point:
- `test_get_returns_200` → **FAIL** — view returns 200 but template is missing (TemplateDoesNotExist error)
- `test_uses_customer_login_template` → **FAIL** — same reason
- `test_authenticated_customer_redirected_to_mine` → **PASS** (dispatch runs before template is needed)
- `test_authenticated_staff_redirected_to_dashboard` → **PASS**
- `test_valid_login_redirects_customer_to_inquiry_mine` → may PASS or FAIL depending on allauth setup

The 2 template tests fail because `website/customer_login.html` doesn't exist yet — that's expected. Proceed to Task 3.

- [ ] **Step 7: Commit**

```powershell
git add website/views.py website/urls.py website/tests/test_views_public.py
git commit -m "feat(website): add CustomerLoginView and /signin/ URL"
```

---

## Task 3: Customer Login Template

**Files:**
- Create: `website/templates/website/customer_login.html`

- [ ] **Step 1: Create the template directory if needed**

```powershell
# website/templates/website/ already exists from Phase 5 — nothing to create
```

- [ ] **Step 2: Create `website/templates/website/customer_login.html`**

```html
{% extends 'website/base.html' %}
{% load socialaccount %}
{% block title %}Sign In — A5 Services{% endblock %}

{% block content %}
<div class="min-h-[calc(100vh-8rem)] flex items-center justify-center py-12 px-4">
  <div class="w-full max-w-sm">

    <div class="text-center mb-8">
      <h1 class="text-2xl font-bold text-slate-900 dark:text-white">Welcome back</h1>
      <p class="text-sm text-slate-500 dark:text-slate-400 mt-1">Sign in to track your inquiries</p>
    </div>

    {# Google OAuth button #}
    <a href="{% provider_login_url 'google' %}"
       class="flex items-center justify-center gap-3 w-full border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors mb-6">
      <svg class="w-5 h-5 flex-shrink-0" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
      </svg>
      Continue with Google
    </a>

    {# Divider #}
    <div class="relative mb-6">
      <div class="absolute inset-0 flex items-center">
        <div class="w-full border-t border-slate-200 dark:border-slate-700"></div>
      </div>
      <div class="relative flex justify-center text-xs text-slate-400 dark:text-slate-500">
        <span class="bg-white dark:bg-slate-900 px-3">or sign in with email</span>
      </div>
    </div>

    {# Error message #}
    {% if form.errors %}
    <div class="mb-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-xl px-4 py-3 text-sm text-red-600 dark:text-red-400">
      Invalid email or password. Please try again.
    </div>
    {% endif %}

    {# Login form — allauth's form has 'login' (email/username) and 'password' fields #}
    <form method="post" class="space-y-4">
      {% csrf_token %}
      <input type="hidden" name="next" value="{{ next }}">
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">
          Email
        </label>
        <input type="text" name="{{ form.login.html_name }}" autofocus
               value="{{ form.login.value|default:'' }}"
               autocomplete="email"
               class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5
                      bg-white dark:bg-slate-800 text-slate-900 dark:text-white
                      focus:outline-none focus:ring-2 focus:ring-primary-400">
      </div>
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">
          Password
        </label>
        <input type="password" name="{{ form.password.html_name }}"
               autocomplete="current-password"
               class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5
                      bg-white dark:bg-slate-800 text-slate-900 dark:text-white
                      focus:outline-none focus:ring-2 focus:ring-primary-400">
      </div>
      <button type="submit"
              class="w-full bg-primary-500 hover:bg-primary-600 text-white font-bold py-2.5 rounded-xl transition-colors">
        Sign In
      </button>
    </form>

    {# Footer links #}
    <div class="mt-6 flex items-center justify-between text-sm">
      <a href="{% url 'account_reset_password' %}"
         class="text-slate-400 dark:text-slate-500 hover:text-primary-500 transition-colors">
        Forgot password?
      </a>
      <a href="{% url 'account_signup' %}"
         class="font-semibold text-primary-500 hover:text-primary-600 transition-colors">
        Create account →
      </a>
    </div>

  </div>
</div>
{% endblock %}
```

- [ ] **Step 3: Run template tests — all 5 should pass now**

```powershell
python manage.py test website.tests.test_views_public.CustomerLoginViewTest -v 2
```

Expected: 5 tests, 0 failures.

- [ ] **Step 4: Commit**

```powershell
git add website/templates/website/customer_login.html
git commit -m "feat(website): add customer login template with Google OAuth and email/password form"
```

---

## Task 4: Customer Signup Template

**Files:**
- Create: `website/templates/account/signup.html`

This overrides allauth's built-in signup template. Django's `APP_DIRS=True` finds `website/templates/account/signup.html` as `account/signup.html`, overriding allauth's packaged version.

- [ ] **Step 1: Create the template directory**

```powershell
New-Item -ItemType Directory -Force "D:\System_Project\website\templates\account" | Out-Null
```

- [ ] **Step 2: Create `website/templates/account/signup.html`**

```html
{% extends 'website/base.html' %}
{% load socialaccount %}
{% block title %}Create Account — A5 Services{% endblock %}

{% block content %}
<div class="min-h-[calc(100vh-8rem)] flex items-center justify-center py-12 px-4">
  <div class="w-full max-w-sm">

    <div class="text-center mb-8">
      <h1 class="text-2xl font-bold text-slate-900 dark:text-white">Create your account</h1>
      <p class="text-sm text-slate-500 dark:text-slate-400 mt-1">Track and manage your inquiries</p>
    </div>

    {# Google OAuth button #}
    <a href="{% provider_login_url 'google' %}"
       class="flex items-center justify-center gap-3 w-full border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors mb-6">
      <svg class="w-5 h-5 flex-shrink-0" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
      </svg>
      Continue with Google
    </a>

    {# Divider #}
    <div class="relative mb-6">
      <div class="absolute inset-0 flex items-center">
        <div class="w-full border-t border-slate-200 dark:border-slate-700"></div>
      </div>
      <div class="relative flex justify-center text-xs text-slate-400 dark:text-slate-500">
        <span class="bg-white dark:bg-slate-900 px-3">or register with email</span>
      </div>
    </div>

    {# Validation errors #}
    {% if form.errors %}
    <div class="mb-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-xl px-4 py-3 text-sm text-red-600 dark:text-red-400 space-y-1">
      {% for field in form %}
        {% for error in field.errors %}<p>{{ error }}</p>{% endfor %}
      {% endfor %}
      {% for error in form.non_field_errors %}<p>{{ error }}</p>{% endfor %}
    </div>
    {% endif %}

    {# Signup form — allauth fields: email, password1, password2 #}
    <form method="post" class="space-y-4">
      {% csrf_token %}
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">
          Email
        </label>
        <input type="email" name="{{ form.email.html_name }}"
               value="{{ form.email.value|default:'' }}" autofocus
               autocomplete="email"
               class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5
                      bg-white dark:bg-slate-800 text-slate-900 dark:text-white
                      focus:outline-none focus:ring-2 focus:ring-primary-400">
      </div>
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">
          Password
        </label>
        <input type="password" name="{{ form.password1.html_name }}"
               autocomplete="new-password"
               class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5
                      bg-white dark:bg-slate-800 text-slate-900 dark:text-white
                      focus:outline-none focus:ring-2 focus:ring-primary-400">
      </div>
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">
          Confirm Password
        </label>
        <input type="password" name="{{ form.password2.html_name }}"
               autocomplete="new-password"
               class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5
                      bg-white dark:bg-slate-800 text-slate-900 dark:text-white
                      focus:outline-none focus:ring-2 focus:ring-primary-400">
      </div>
      <button type="submit"
              class="w-full bg-primary-500 hover:bg-primary-600 text-white font-bold py-2.5 rounded-xl transition-colors">
        Create Account
      </button>
    </form>

    <p class="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
      Already have an account?
      <a href="{% url 'website:customer_login' %}"
         class="font-semibold text-primary-500 hover:text-primary-600 transition-colors">
        Sign in
      </a>
    </p>

  </div>
</div>
{% endblock %}
```

- [ ] **Step 3: Verify signup page renders correctly**

```powershell
python manage.py check
```

Then visit `http://127.0.0.1:8000/accounts/signup/` in a browser (unauthenticated). Expected: customer-branded page with Google button, email, password, confirm password fields.

- [ ] **Step 4: Run the full signup test class**

```powershell
python manage.py test website.tests.test_views_public.CustomerSignupTest -v 2
```

Expected: 2 tests, 0 failures.

- [ ] **Step 5: Commit**

```powershell
git add website/templates/account/signup.html
git commit -m "feat(website): add customer-branded allauth signup template"
```

---

## Task 5: Update Navigation Links

**Files:**
- Modify: `website/templates/website/base.html`

Two places in `website/base.html` link to `account_login` — both need to point to `website:customer_login`.

- [ ] **Step 1: Update mobile nav (line ~55)**

Find this in `website/base.html`:
```html
        <a href="{% url 'account_login' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">Sign in with Google</a>
```

Replace with:
```html
        <a href="{% url 'website:customer_login' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">Sign in</a>
```

- [ ] **Step 2: Update desktop nav (line ~80)**

Find this in `website/base.html`:
```html
          <a href="{% url 'account_login' %}" class="hidden md:inline text-sm font-semibold bg-primary-500 hover:bg-primary-600 text-white px-4 py-1.5 rounded-full transition-colors">Sign in</a>
```

Replace with:
```html
          <a href="{% url 'website:customer_login' %}" class="hidden md:inline text-sm font-semibold bg-primary-500 hover:bg-primary-600 text-white px-4 py-1.5 rounded-full transition-colors">Sign in</a>
```

- [ ] **Step 3: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: all pre-existing tests pass, new tests pass. Pre-existing failures (3 `DashboardStatsTest` timezone tests) are known and unrelated to this feature.

- [ ] **Step 4: Commit**

```powershell
git add website/templates/website/base.html
git commit -m "feat(website): point Sign-in nav links to customer login page at /signin/"
```

---

## Final Verification

- [ ] **Manual smoke test**

```
1. Start dev server: python manage.py runserver

2. Visit http://127.0.0.1:8000/
   → "Sign in" button in top-right nav → should go to /signin/
   → Page shows "Welcome back", Google button, email/password form, "Create account" link

3. Click "Create account" → /accounts/signup/
   → Customer-branded page with Google button, email, 2x password

4. Register with a test email (e.g., testcustomer@example.com, Password123!)
   → Should redirect to /inquiries/mine/ (not /dashboard/)
   → If no Customer profile, redirected to /contact/ with a message (existing behavior)

5. Sign out. Visit /signin/. Log in with the email just created.
   → Redirected to /inquiries/mine/

6. Sign out. Visit /accounts/login/ directly.
   → Should show the STAFF login (username/password, "Staff sign in" label, NO Google button)
   → Staff login is completely unchanged.

7. Sign in as admin via /accounts/login/.
   → Redirected to /dashboard/ (unchanged behavior).
```

- [ ] **Run full suite one last time**

```powershell
python manage.py test -v 2 2>&1 | Select-String -Pattern "ERROR|FAIL|OK|test_"
```

Expected: 237 pass, 3 fail (pre-existing `DashboardStatsTest` timezone failures only).
