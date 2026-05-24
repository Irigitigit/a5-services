# Customer UX Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix three customer-facing gaps: branded allauth pages (Google OAuth), correct post-logout redirect to `/`, and two-way inquiry thread chat so customers can reply to staff messages.

**Architecture:** Two settings changes fix logout behavior. One new template file (`website/templates/allauth/layouts/base.html`) overrides allauth's root layout — Django's `APP_DIRS` loader finds the `website` app template before allauth's bundled copy, so every allauth-managed page automatically gets the customer navbar and Tailwind styling. A second template override (`website/templates/socialaccount/login.html`) styles the Google OAuth confirmation button. The two-way chat adds one view, one URL, fixes the context key passed from `inquiry_mine_detail`, and updates two lines in the existing detail template. No model changes, no migrations.

**Tech Stack:** Django 4.2 LTS, django-allauth 65.x, Tailwind CDN, django-ratelimit.

---

## File Map

| File | Action | Purpose |
|------|--------|---------|
| `config/settings.py` | Modify | Add `ACCOUNT_LOGOUT_ON_GET = True`; fix `LOGOUT_REDIRECT_URL = '/'` |
| `website/templates/allauth/layouts/base.html` | **Create** | Override allauth root layout — wraps every allauth page in `website/base.html` |
| `website/templates/socialaccount/login.html` | **Create** | Tailwind-styled Google OAuth confirmation page (replaces unstyled allauth button) |
| `website/views.py` | Modify | Fix `inquiry_mine_detail` context keys; add `inquiry_customer_reply` view |
| `website/urls.py` | Modify | Add `/inquiries/mine/<pk>/reply/` URL |
| `website/templates/website/inquiry_mine_detail.html` | Modify | Fix form `action`; fix `reply.sender` check (avoids `AttributeError` on `author=None`) |
| `website/tests/test_views_public.py` | Modify | Add `LogoutBehaviourTest` and `AllauthBrandingTest` classes |
| `website/tests/test_views_customer.py` | Modify | Update `test_thread_in_context`; add `test_can_reply_in_context`; add `InquiryCustomerReplyTest` |

---

## Task 1: Fix logout settings

**Files:**
- Modify: `config/settings.py`
- Modify: `website/tests/test_views_public.py`

**Background:** `LOGOUT_REDIRECT_URL` is currently `'/accounts/login/'` (the staff login). Customers who sign out land on the wrong page. `ACCOUNT_LOGOUT_ON_GET = True` tells allauth to log the user out immediately on a GET request, skipping the "Are you sure?" confirmation screen.

- [ ] **Step 1: Write failing tests**

Open `website/tests/test_views_public.py`. Add this import at the top if not already present:

```python
from django.contrib.auth import get_user_model
```

Append this class at the end of the file:

```python
class LogoutBehaviourTest(TestCase):
    def test_logout_redirects_to_landing(self):
        """Authenticated user GET /accounts/logout/ → redirects to / (landing page)."""
        user = User.objects.create_user(username='logout_user', password='pass', role='customer')
        self.client.login(username='logout_user', password='pass')
        response = self.client.get(reverse('account_logout'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/')

    def test_logout_skips_confirmation_page(self):
        """GET /accounts/logout/ logs out immediately — does not render a confirmation form."""
        user = User.objects.create_user(username='logout_user2', password='pass', role='customer')
        self.client.login(username='logout_user2', password='pass')
        response = self.client.get(reverse('account_logout'))
        # 302 = immediate redirect (logged out). 200 would mean it showed the confirmation form.
        self.assertEqual(response.status_code, 302)
```

- [ ] **Step 2: Run to confirm failure**

```powershell
cd D:\System_Project
.\venv\Scripts\Activate.ps1
python manage.py test website.tests.test_views_public.LogoutBehaviourTest -v 2
```

Expected: `test_logout_redirects_to_landing` FAILS — asserts `/` but response `Location` is `/accounts/login/`.

- [ ] **Step 3: Apply the settings fix**

In `config/settings.py`, find the Auth redirects block (around line 160) and make these two changes:

```python
# BEFORE:
LOGIN_REDIRECT_URL    = '/dashboard/'
LOGOUT_REDIRECT_URL   = '/accounts/login/'

# AFTER:
LOGIN_REDIRECT_URL    = '/dashboard/'
LOGOUT_REDIRECT_URL   = '/'
```

Then find the allauth settings block (around line 164) and add `ACCOUNT_LOGOUT_ON_GET` immediately after `ACCOUNT_LOGOUT_REDIRECT_URL`:

```python
# BEFORE:
ACCOUNT_LOGOUT_REDIRECT_URL     = '/'
ACCOUNT_ADAPTER             = 'website.adapters.CustomerAccountAdapter'

# AFTER:
ACCOUNT_LOGOUT_REDIRECT_URL     = '/'
ACCOUNT_LOGOUT_ON_GET           = True   # skip "Are you sure?" confirmation page
ACCOUNT_ADAPTER             = 'website.adapters.CustomerAccountAdapter'
```

- [ ] **Step 4: Run to confirm tests pass**

```powershell
python manage.py test website.tests.test_views_public.LogoutBehaviourTest -v 2
```

Expected: Both tests PASS.

- [ ] **Step 5: Run full suite — no regressions**

```powershell
python manage.py test -v 1
```

Expected: All pre-existing tests pass.

- [ ] **Step 6: Commit**

```powershell
git add config/settings.py website/tests/test_views_public.py
git commit -m "fix(auth): skip logout confirmation; redirect to landing after sign-out"
```

---

## Task 2: Allauth layout branding override

**Files:**
- Create: `website/templates/allauth/layouts/base.html`
- Create: `website/templates/socialaccount/login.html`
- Modify: `website/tests/test_views_public.py`

**How template override works:** `TEMPLATES` is configured with `APP_DIRS=True`. Django searches each installed app's `templates/` folder in `INSTALLED_APPS` order. `website` appears before `allauth` in `INSTALLED_APPS`, so `website/templates/allauth/layouts/base.html` shadows allauth's bundled copy. Every allauth page that extends `allauth/layouts/base.html` (account login, Google OAuth confirmation, logout confirmation, signup, password reset) inherits the customer navbar and Tailwind design automatically — no per-page overrides needed.

- [ ] **Step 1: Write failing branding test**

Append to `website/tests/test_views_public.py`:

```python
class AllauthBrandingTest(TestCase):
    def test_allauth_login_uses_website_base(self):
        """allauth's /accounts/login/ renders inside website/base.html via layout override."""
        response = self.client.get('/accounts/login/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'website/base.html')

    def test_allauth_login_uses_our_layout_override(self):
        """Our allauth/layouts/base.html override is active, not allauth's bundled version."""
        response = self.client.get('/accounts/login/')
        self.assertTemplateUsed(response, 'allauth/layouts/base.html')
```

- [ ] **Step 2: Run to confirm failure**

```powershell
python manage.py test website.tests.test_views_public.AllauthBrandingTest -v 2
```

Expected: FAIL — `website/base.html` is not in the template list (allauth's own base is used instead).

- [ ] **Step 3: Create the required directories**

```powershell
New-Item -ItemType Directory -Force "D:\System_Project\website\templates\allauth\layouts"
New-Item -ItemType Directory -Force "D:\System_Project\website\templates\socialaccount"
```

- [ ] **Step 4: Create `website/templates/allauth/layouts/base.html`**

```html
{% extends 'website/base.html' %}
{% block content %}
<div class="max-w-md mx-auto px-4 py-16">
  {% block body %}{% endblock %}
</div>
{% endblock %}
```

The `body` block is what allauth's child templates fill in. Wrapping it in a centred `max-w-md` container with generous vertical padding gives every allauth form comfortable breathing room below the customer navbar.

- [ ] **Step 5: Run the branding tests**

```powershell
python manage.py test website.tests.test_views_public.AllauthBrandingTest -v 2
```

Expected: Both PASS.

- [ ] **Step 6: Create `website/templates/socialaccount/login.html`**

The Google OAuth intermediate "Connect your account?" page renders its button via allauth's `{% element button %}` tag, which produces an unstyled `<button>`. Override the entire template with a Tailwind-styled version. The form posts to the current URL without an explicit `action` — this is how allauth's default template works and is correct for this confirmation step:

```html
{% extends "socialaccount/base_entrance.html" %}
{% load i18n %}
{% block head_title %}Sign In — A5 Services{% endblock %}
{% block body %}
<div class="text-center mb-6">
  <h1 class="text-xl font-bold text-slate-900 dark:text-white font-serif mb-1">
    Continue with Google
  </h1>
  <p class="text-sm text-slate-500 dark:text-slate-400">
    Connect your Google account to access A5 Services.
  </p>
</div>

<form method="post">
  {% csrf_token %}
  {{ form.as_p }}
  <button type="submit"
    class="w-full bg-primary-500 hover:bg-primary-600 active:scale-[0.97] text-white font-semibold
           px-6 py-3 rounded-xl text-sm transition-all duration-150 mt-4
           focus:outline-none focus:ring-2 focus:ring-primary-400 focus:ring-offset-2">
    {% trans "Continue" %}
  </button>
</form>

<p class="text-center mt-4 text-xs text-slate-400">
  <a href="{% url 'website:landing' %}" class="hover:text-primary-500 transition-colors">
    ← Back to A5 Services
  </a>
</p>
{% endblock %}
```

- [ ] **Step 7: Run full website test suite**

```powershell
python manage.py test website -v 1
```

Expected: All tests pass.

- [ ] **Step 8: Commit**

```powershell
git add website/templates/allauth/ website/templates/socialaccount/ website/tests/test_views_public.py
git commit -m "feat(website): brand allauth pages with website/base.html layout override"
```

---

## Task 3: Fix `inquiry_mine_detail` view context

**Files:**
- Modify: `website/views.py` (last 4 lines of `inquiry_mine_detail`)
- Modify: `website/tests/test_views_customer.py`

**Background:** The view currently passes `thread` in the context dict, but the template loops over `{% for reply in replies %}`. This means the reply thread is silently empty for every customer. Additionally, `can_reply` is never set, so the reply form is permanently hidden.

- [ ] **Step 1: Update the existing test first**

In `website/tests/test_views_customer.py`, replace the `test_thread_in_context` method (lines 93–101) with two corrected tests:

```python
    def test_replies_in_context(self):
        """Context key is 'replies' (not 'thread') and contains InquiryMessages."""
        InquiryMessage.objects.create(
            inquiry=self.inquiry,
            sender=InquiryMessage.Sender.CUSTOMER,
            body='Hello staff',
        )
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertIn('replies', response.context)
        self.assertEqual(response.context['replies'].count(), 1)

    def test_can_reply_in_context(self):
        """Context always contains can_reply=True so the reply form is visible."""
        self.client.login(username='cust_user', password='pass')
        response = self.client.get(self.url)
        self.assertTrue(response.context.get('can_reply'))
```

- [ ] **Step 2: Run to confirm failure**

```powershell
python manage.py test website.tests.test_views_customer.InquiryMineDetailViewTest -v 2
```

Expected: `test_replies_in_context` FAILS with KeyError (`replies` not in context).

- [ ] **Step 3: Fix the view**

In `website/views.py`, find the return statement at the end of `inquiry_mine_detail` and replace it:

```python
# BEFORE:
    return render(request, 'website/inquiry_mine_detail.html', {
        'inquiry': inquiry,
        'thread':  thread,
    })

# AFTER:
    return render(request, 'website/inquiry_mine_detail.html', {
        'inquiry':   inquiry,
        'replies':   thread,
        'can_reply': True,
    })
```

- [ ] **Step 4: Run to confirm tests pass**

```powershell
python manage.py test website.tests.test_views_customer.InquiryMineDetailViewTest -v 2
```

Expected: All tests in `InquiryMineDetailViewTest` PASS.

- [ ] **Step 5: Commit**

```powershell
git add website/views.py website/tests/test_views_customer.py
git commit -m "fix(website): pass 'replies' and 'can_reply=True' in inquiry_mine_detail context"
```

---

## Task 4: Add `inquiry_customer_reply` view + URL

**Files:**
- Modify: `website/views.py` (append new view)
- Modify: `website/urls.py` (add URL pattern)
- Modify: `website/tests/test_views_customer.py` (add test class)

**Background:** The data model already supports two-way chat (`InquiryMessage` has `sender=CUSTOMER/STAFF`). This task wires up the customer-facing POST endpoint. Rate-limited to 10/h per user/IP. No status change on the inquiry (unlike the staff reply which moves it to `contacted`).

- [ ] **Step 1: Write failing tests for the new view**

Append this class to `website/tests/test_views_customer.py`:

```python
class InquiryCustomerReplyTest(TestCase):
    def setUp(self):
        self.user = _make_customer_user(username='reply_user')
        self.customer = _make_customer_record(self.user)
        self.inquiry = _make_inquiry(customer=self.customer)
        self.url = reverse('website:inquiry_customer_reply', args=[self.inquiry.pk])

    def test_customer_can_reply(self):
        """POST creates an InquiryMessage with sender=CUSTOMER and redirects to detail."""
        self.client.login(username='reply_user', password='pass')
        response = self.client.post(self.url, {'body': 'Follow-up message'})
        self.assertRedirects(
            response,
            reverse('website:inquiry_mine_detail', args=[self.inquiry.pk]),
        )
        msg = InquiryMessage.objects.filter(inquiry=self.inquiry).last()
        self.assertEqual(msg.body, 'Follow-up message')
        self.assertEqual(msg.sender, InquiryMessage.Sender.CUSTOMER)

    def test_anonymous_cannot_reply(self):
        """Unauthenticated POST returns 403."""
        response = self.client.post(self.url, {'body': 'Spam'})
        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_reply_to_other_inquiry(self):
        """Ownership check: POST to another customer's inquiry returns 404."""
        other_user = User.objects.create_user(username='other_c', password='pass', role='customer')
        other_cust = Customer.objects.create(account=other_user, name='Other', phone='0918')
        other_inquiry = _make_inquiry(customer=other_cust)
        self.client.login(username='reply_user', password='pass')
        response = self.client.post(
            reverse('website:inquiry_customer_reply', args=[other_inquiry.pk]),
            {'body': 'Snooping'},
        )
        self.assertEqual(response.status_code, 404)

    def test_empty_body_does_not_create_message(self):
        """Blank body is silently ignored — no InquiryMessage is created."""
        self.client.login(username='reply_user', password='pass')
        count_before = InquiryMessage.objects.filter(inquiry=self.inquiry).count()
        self.client.post(self.url, {'body': '   '})
        self.assertEqual(
            InquiryMessage.objects.filter(inquiry=self.inquiry).count(),
            count_before,
        )

    def test_staff_cannot_use_customer_reply_endpoint(self):
        """Staff user POST returns 403 — this endpoint is for customers only."""
        staff = User.objects.create_user(username='staff_reply', password='pass', role='staff')
        self.client.login(username='staff_reply', password='pass')
        response = self.client.post(self.url, {'body': 'Staff snooping'})
        self.assertEqual(response.status_code, 403)

    def test_get_redirects_to_detail(self):
        """GET request redirects back to the detail page without creating a message."""
        self.client.login(username='reply_user', password='pass')
        response = self.client.get(self.url)
        self.assertRedirects(
            response,
            reverse('website:inquiry_mine_detail', args=[self.inquiry.pk]),
        )
```

- [ ] **Step 2: Run to confirm failure**

```powershell
python manage.py test website.tests.test_views_customer.InquiryCustomerReplyTest -v 2
```

Expected: FAIL — `NoReverseMatch` for `website:inquiry_customer_reply` (URL not yet defined).

- [ ] **Step 3: Add the URL pattern**

In `website/urls.py`, add the reply URL immediately after the `inquiry_mine_detail` line. The customer URLs block should look like this after the change:

```python
    # Customer history — listed before <int:pk> patterns for clarity
    path('inquiries/mine/',                   views.inquiry_mine,             name='inquiry_mine'),
    path('inquiries/mine/<int:pk>/',          views.inquiry_mine_detail,      name='inquiry_mine_detail'),
    path('inquiries/mine/<int:pk>/reply/',    views.inquiry_customer_reply,   name='inquiry_customer_reply'),
```

- [ ] **Step 4: Run again — should fail differently**

```powershell
python manage.py test website.tests.test_views_customer.InquiryCustomerReplyTest -v 2
```

Expected: FAIL — `AttributeError: module 'website.views' has no attribute 'inquiry_customer_reply'` (URL resolves but view is missing).

- [ ] **Step 5: Add the view**

In `website/views.py`, append the following after the `inquiry_mine_detail` function:

```python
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
```

- [ ] **Step 6: Run all customer reply tests**

```powershell
python manage.py test website.tests.test_views_customer.InquiryCustomerReplyTest -v 2
```

Expected: All 6 tests PASS.

- [ ] **Step 7: Run full test suite — no regressions**

```powershell
python manage.py test -v 1
```

Expected: All tests pass.

- [ ] **Step 8: Commit**

```powershell
git add website/views.py website/urls.py website/tests/test_views_customer.py
git commit -m "feat(website): add inquiry_customer_reply view and URL for two-way chat"
```

---

## Task 5: Fix `inquiry_mine_detail.html` template

**Files:**
- Modify: `website/templates/website/inquiry_mine_detail.html`

**Two bugs to fix:**

1. **Missing form `action`** — The `<form method="post">` on line 48 has no `action` attribute, so it POSTs to the current URL (`/inquiries/mine/<pk>/`). That URL has no POST handler and returns a 405 or silently does nothing. It must POST to the new reply URL.

2. **`reply.author.role` raises `AttributeError`** — The initial inquiry message is stored as an `InquiryMessage` with `author=None` (set by `inquiry_submit`). When the template iterates `{% for reply in replies %}` and hits a message with `author=None`, accessing `reply.author.role` raises `AttributeError` and the page crashes. Use `reply.sender` (always set) instead.

- [ ] **Step 1: Fix the `sender` check on line 28**

In `website/templates/website/inquiry_mine_detail.html`, replace:

```html
      {% if reply.author.role == 'customer' %}
```

with:

```html
      {% if reply.sender == 'customer' %}
```

- [ ] **Step 2: Fix the form `action` on line 48**

Replace:

```html
  <form method="post" class="space-y-3">
```

with:

```html
  <form method="post" action="{% url 'website:inquiry_customer_reply' inquiry.pk %}" class="space-y-3">
```

- [ ] **Step 3: Verify the full page renders without errors**

```powershell
python manage.py test website.tests.test_views_customer -v 2
```

Expected: All tests in `InquiryMineDetailViewTest` and `InquiryCustomerReplyTest` PASS.

- [ ] **Step 4: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: All tests pass, zero regressions.

- [ ] **Step 5: Commit**

```powershell
git add website/templates/website/inquiry_mine_detail.html
git commit -m "fix(website): fix reply form action and sender check in inquiry_mine_detail template"
```

---

## Final Verification

- [ ] **Run the full test suite one last time**

```powershell
python manage.py test -v 2
```

Expected: All tests pass.

- [ ] **Manual smoke test**

```
1. python manage.py runserver

2. LOGOUT:
   Sign in as a customer → click "Sign out" in the navbar
   → lands on / (home page). NOT /accounts/login/.

3. ALLAUTH BRANDING:
   Visit /accounts/login/ (the allauth page, not /signin/)
   → renders inside the customer navbar with Tailwind styling.

4. TWO-WAY CHAT:
   Sign in as a customer → navigate to /inquiries/mine/<pk>/
   → reply form is visible at the bottom of the thread.
   Type a message → click "Send Reply"
   → new message bubble appears on the right side (customer bubble).

5. STAFF SEES CUSTOMER REPLY:
   Sign in as staff → navigate to /inquiries/<pk>/
   → the customer's reply appears in the staff thread view (same InquiryMessage model).
```
