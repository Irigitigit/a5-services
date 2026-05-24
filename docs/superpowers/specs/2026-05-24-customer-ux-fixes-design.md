# Customer UX Fixes — Branding, Logout, Chat

## Goal

Three targeted improvements to the customer-facing experience:

1. **Allauth page branding** — The Google OAuth intermediate page and any other allauth-managed pages (logout confirmation, password reset, etc.) render in plain unstyled HTML. Override the allauth base layout so every allauth page inherits `website/base.html`.
2. **Logout redirect** — After signing out, customers land on `/accounts/login/` (the staff login). Fix `LOGOUT_REDIRECT_URL` and skip the redundant logout confirmation page.
3. **Two-way inquiry chat** — Customers can already view staff replies in the thread, but cannot send follow-up messages. Add a customer reply endpoint so the inquiry thread is a real two-way conversation. Customers may reply at any time (Option A).

No model changes. No migrations needed.

---

## Architecture

### Fix 1 + 2: Allauth layout override + logout settings

The chain for allauth's social account pages:

```
socialaccount/login.html
  → socialaccount/base_entrance.html
    → allauth/layouts/entrance.html
      → allauth/layouts/base.html   ← override this one file
```

Create `website/templates/allauth/layouts/base.html` that extends `website/base.html`.
This single override re-skins **every allauth page** — Google OAuth confirmation,
logout confirmation, password reset, email change — with the customer-facing navbar
and Tailwind design.

Block mapping: allauth's pages fill a `body` block → we map that into `website/base.html`'s `content` block.

**Settings changes:**
- `ACCOUNT_LOGOUT_ON_GET = True` — log out immediately on GET request; skip the
  redundant "Are you sure?" confirmation step.
- `LOGOUT_REDIRECT_URL = '/'` — fix the fallback (was `'/accounts/login/'`);
  `ACCOUNT_LOGOUT_REDIRECT_URL = '/'` is already set.

### Fix 3: Customer reply view

New view `inquiry_customer_reply(request, pk)` mirrors the existing `inquiry_reply`
(staff side) but scoped to the customer portal:

| | Staff reply | Customer reply |
|---|---|---|
| URL | `/inquiries/<pk>/reply/` | `/inquiries/mine/<pk>/reply/` |
| Auth | `@staff_required` | authenticated customer owning the inquiry |
| `sender` | `STAFF` | `CUSTOMER` |
| Status change | Sets inquiry → `contacted` if `new` | No status change |
| Rate limit | `3/h` | `10/h` |

Fix `inquiry_mine_detail` view: it currently passes `thread` but the template loops
over `replies`. Rename the context key to `replies` and add `can_reply=True`.

---

## Components

### 1. `website/templates/allauth/layouts/base.html` (new)

```html
{% extends 'website/base.html' %}
{% block content %}
  {% block body %}{% endblock %}
{% endblock %}
```

Placed in `website/templates/allauth/layouts/` — Django's `APP_DIRS=True` loader
finds app templates before installed-package templates, so this overrides allauth's
bundled `allauth/layouts/base.html`.

### 2. Settings (`config/settings.py`)

```python
ACCOUNT_LOGOUT_ON_GET       = True   # skip "Are you sure?" confirmation
LOGOUT_REDIRECT_URL         = '/'    # was '/accounts/login/' — defensive fix
```

`ACCOUNT_LOGOUT_REDIRECT_URL = '/'` is already set and remains unchanged.

### 3. `inquiry_customer_reply` view (`website/views.py`)

```python
@_ratelimit(key='user_or_ip', rate='10/h', method='POST', block=True)
def inquiry_customer_reply(request, pk):
    """POST /inquiries/mine/<pk>/reply/ — customer sends a follow-up message."""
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

### 4. URL (`website/urls.py`)

```python
path('inquiries/mine/<int:pk>/reply/', views.inquiry_customer_reply, name='inquiry_customer_reply'),
```

### 5. Fix `inquiry_mine_detail` view (`website/views.py`)

Change the context from `thread` to `replies`, and add `can_reply=True`:

```python
# Before:
return render(request, 'website/inquiry_mine_detail.html', {
    'inquiry': inquiry,
    'thread':  thread,
})

# After:
return render(request, 'website/inquiry_mine_detail.html', {
    'inquiry':   inquiry,
    'replies':   thread,
    'can_reply': True,
})
```

### 6. Fix `inquiry_mine_detail.html` template (`website/templates/website/inquiry_mine_detail.html`)

The form currently has no `action` attribute (POSTs to the current page). Update to
POST to the new reply URL:

```html
<form method="post" action="{% url 'website:inquiry_customer_reply' inquiry.pk %}" class="space-y-3">
```

Also fix the conditional check for customer-authored replies. The current template
checks `reply.author.role == 'customer'` which will raise `AttributeError` when
`author` is `None` (the initial inquiry message has `author=None`). The loop is over
`replies` (the `InquiryMessage` queryset), not the initial message, so `author` is
always set for reply messages — but use `.sender` field instead to be safe:

```html
{% if reply.sender == 'customer' %}
```

---

## Authentication Flows

### Google OAuth (fixed)

1. Customer clicks "Sign in with Google" → `/accounts/google/login/`
2. allauth shows an intermediate page — **now branded** (uses `website/base.html`)
3. Customer clicks "Continue" → Google OAuth dance
4. `CustomerSocialAccountAdapter` sets `role='customer'`, redirects to `/inquiries/mine/`

### Logout (fixed)

1. Customer clicks "Sign out" → GET `/accounts/logout/`
2. `ACCOUNT_LOGOUT_ON_GET = True` → logs out immediately, no confirmation page
3. Redirects to `/` (landing page) via `ACCOUNT_LOGOUT_REDIRECT_URL = '/'`

### Customer reply

1. Customer views inquiry detail at `/inquiries/mine/<pk>/`
2. Reply form is always visible (`can_reply=True`)
3. Customer types reply → POST to `/inquiries/mine/<pk>/reply/`
4. `inquiry_customer_reply` validates ownership, creates `InquiryMessage(sender=CUSTOMER)`
5. Redirects back to the same detail page — new message appears in thread

Staff sees the customer reply in the staff-side `inquiry_detail` view (same
`InquiryMessage` model, no changes needed to staff views).

---

## Files Changed

| File | Action |
|---|---|
| `website/templates/allauth/layouts/base.html` | New — layout override |
| `config/settings.py` | Add `ACCOUNT_LOGOUT_ON_GET`, fix `LOGOUT_REDIRECT_URL` |
| `website/views.py` | Add `inquiry_customer_reply`; fix `inquiry_mine_detail` context |
| `website/urls.py` | Add customer reply URL |
| `website/templates/website/inquiry_mine_detail.html` | Fix form `action`, fix `reply.sender` check |

No model changes. No migrations.

---

## Tests

New test class `InquiryCustomerReplyTest` in `website/tests/test_views_customer.py`:

- `test_customer_can_reply` — POST to `/inquiries/mine/<pk>/reply/` creates an
  `InquiryMessage` with `sender='customer'` and redirects back to detail
- `test_anonymous_cannot_reply` — unauthenticated POST returns 403 or redirect
- `test_customer_cannot_reply_to_other_inquiry` — ownership check; POST to another
  customer's inquiry returns 404
- `test_empty_body_does_not_create_message` — blank body is silently ignored
- `test_staff_cannot_use_customer_reply_endpoint` — staff POST returns 403

Update `InquiryMineDetailViewTest`:
- `test_can_reply_in_context` — context contains `can_reply=True`
- `test_replies_in_context` — context contains `replies` queryset (not `thread`)

New test for allauth layout override:
- `test_allauth_layout_renders_website_base` — GET `/accounts/google/login/` (mocked)
  returns 200 with customer-branded template (check for `website/base.html` in
  `response.templates`)

New test for logout:
- `test_logout_redirects_to_landing` — GET `/accounts/logout/` while authenticated
  redirects to `/`
