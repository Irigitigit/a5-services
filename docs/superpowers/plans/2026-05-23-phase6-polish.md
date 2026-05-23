# Phase 6 — Polish & Production Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform A5 Services from a functionally complete but visually minimal Django POS into a branded, mobile-friendly, production-ready system with receipt PDF delivery and hardened security.

**Architecture:** Design-system-first. Task 1 builds the shared Tailwind CDN config + CSS custom properties foundation. The public website (Tasks 2–3), admin interface (Tasks 4–6), receipt PDF (Tasks 7–8), and security hardening (Tasks 9–10) all build on top. UI tasks (1–6) use `/ui-ux-pro-max` for implementation and `/emil-design-eng` for evaluation. Node.js is unavailable in the shell — use Tailwind CDN with inline `<script>tailwind.config = {...}</script>` in both base templates instead of a compiled build.

**Tech Stack:** Django 4.2, Tailwind CSS CDN (`darkMode: 'class'`), Plus Jakarta Sans + Lora (Google Fonts), WeasyPrint (PDF), django-ratelimit 4.1.0, Python 3.11+, SQLite dev.

**Baseline:** 231 tests passing. **Target:** ~239 tests after Phase 6 (+ 4 receipt + 2 honeypot + 2 permissions).

---

## Project Layout — Files Created or Modified

```
D:\System_Project\
├── config/
│   └── settings.py              ← STATICFILES_DIRS, TEMPLATES DIRS, business info, session settings
├── static/
│   ├── css/
│   │   └── base.css             ← CSS custom properties (created)
│   └── js/
│       └── theme.js             ← dark mode toggle (created)
├── templates/
│   ├── registration/
│   │   └── login.html           ← A5-branded login (created)
│   ├── 403.html                 ← custom 403 (created)
│   └── 404.html                 ← custom 404 (created)
├── website/templates/website/
│   ├── base.html                ← public nav overhaul
│   ├── landing.html             ← hero + service cards
│   ├── services.html            ← tabbed categories + card grid
│   ├── contact.html             ← floating labels + honeypot
│   ├── contact_thanks.html      ← amber checkmark card
│   ├── inquiry_mine.html        ← status pill badges
│   ├── inquiry_mine_detail.html ← chat bubble thread
│   ├── inquiry_list.html        ← tab bar filter (staff)
│   └── inquiry_detail.html      ← chat bubbles + pill actions (staff)
├── core/templates/core/
│   ├── base.html                ← sidebar layout
│   ├── dashboard.html           ← stat tiles + timeline
│   ├── report_*.html            ← consistent report headers (6 files)
│   └── receipt_pdf.html         ← A4 two-half WeasyPrint template (created)
├── core/
│   ├── services.py              ← generate_receipt_pdf(), send_receipt_email() (created)
│   ├── views.py                 ← staff_or_admin_required decorator, receipt_pdf view
│   ├── urls.py                  ← receipt PDF URL
│   └── admin.py                 ← send_receipt_email_action, TransactionAdmin get_readonly_fields
├── printing/admin.py            ← ServiceVariantAdmin get_readonly_fields
├── rentals/admin.py             ← TentTypeAdmin get_readonly_fields
├── website/views.py             ← time honeypot, rate limit tightening
├── website/tests/
│   ├── test_views_public.py     ← SecurityHardeningTest (2 new tests)
│   └── test_views_staff.py      ← cache.clear() in InquiryReplyViewTest.setUp
└── core/tests/
    └── test_views.py            ← ReceiptPDFViewTest (4 new), PermissionTighteningTest (2 new)
```

---

## Task 1: Design System Foundation

**UI task — use `/ui-ux-pro-max` + `/emil-design-eng` evaluation.**

**Files:**
- Create: `static/css/base.css`
- Create: `static/js/theme.js`
- Modify: `config/settings.py`

- [ ] **Step 1: Create the static directory structure**

```powershell
cd D:\System_Project
New-Item -ItemType Directory -Force static\css
New-Item -ItemType Directory -Force static\js
New-Item -ItemType Directory -Force templates\registration
```

- [ ] **Step 2: Write `static/css/base.css`**

```css
/* A5 Services — CSS custom properties for theming */
:root {
  --color-primary: #F59E0B;
  --color-bg: #ffffff;
  --color-surface: #F8FAFC;
  --color-text: #1E293B;
  --color-border: #E2E8F0;
}

.dark {
  --color-bg: #0F172A;
  --color-surface: #1E293B;
  --color-text: #F1F5F9;
  --color-border: #334155;
}

body {
  background-color: var(--color-bg);
  color: var(--color-text);
  font-family: 'Plus Jakarta Sans', sans-serif;
}
```

- [ ] **Step 3: Write `static/js/theme.js`**

```js
// A5 Services dark mode toggle — reads/writes localStorage('theme')
(function () {
  const btn = document.getElementById('theme-toggle');
  if (!btn) return;

  function applyTheme(theme) {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    // Update button icon
    const sun = btn.querySelector('.icon-sun');
    const moon = btn.querySelector('.icon-moon');
    if (sun) sun.style.display = theme === 'dark' ? 'block' : 'none';
    if (moon) moon.style.display = theme === 'dark' ? 'none' : 'block';
  }

  btn.addEventListener('click', function () {
    const current = localStorage.getItem('theme') || 'light';
    const next = current === 'dark' ? 'light' : 'dark';
    localStorage.setItem('theme', next);
    applyTheme(next);
  });

  applyTheme(localStorage.getItem('theme') || 'light');
})();
```

- [ ] **Step 4: Update `config/settings.py` — static files, templates, business info, session security**

Find the `STATIC_URL` line (already set to `'static/'`) and add directly below it:

```python
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
```

Find `TEMPLATES` and change `'DIRS': []` to:

```python
'DIRS': [BASE_DIR / 'templates'],
```

At the bottom of settings.py, append:

```python
# Business identity (used in receipts and emails)
BUSINESS_NAME = "A5 Services"
BUSINESS_ADDRESS = "Your Address Here"
BUSINESS_PHONE = "Your Phone Here"
BUSINESS_EMAIL = "your@email.com"

# Session security
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 43200  # 12 hours
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
```

- [ ] **Step 5: Verify static files load**

```powershell
python manage.py collectstatic --noinput
```

Expected: files copied to `staticfiles/` with no errors.

- [ ] **Step 6: Run full test suite — confirm 231 still pass**

```powershell
python manage.py test -v 1
```

Expected: 231 tests pass.

- [ ] **Step 7: Commit**

```powershell
git add static\ templates\ config\settings.py
git commit -m "feat(design): add design system foundation — CSS vars, dark mode JS, static dirs, business settings"
```

---

## Task 2: Public Website — Base Template + Main Pages

**UI task — use `/ui-ux-pro-max` + `/emil-design-eng` evaluation.**

**Files:**
- Modify: `website/templates/website/base.html`
- Modify: `website/templates/website/landing.html`
- Modify: `website/templates/website/services.html`
- Modify: `website/templates/website/contact.html`
- Modify: `website/templates/website/contact_thanks.html`

- [ ] **Step 1: Rewrite `website/templates/website/base.html`**

Replace the entire file:

```html
{% load static %}
<!DOCTYPE html>
<html lang="en" class="">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{% block title %}A5 Services{% endblock %}</title>

  {# Prevent dark mode flash #}
  <script>
    const _t = localStorage.getItem('theme') || 'light';
    if (_t === 'dark') document.documentElement.classList.add('dark');
  </script>

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&family=Lora:ital,wght@0,400;0,700;1,400&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{% static 'css/base.css' %}">

  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          fontFamily: {
            sans: ['Plus Jakarta Sans', 'sans-serif'],
            serif: ['Lora', 'serif'],
          },
          colors: {
            primary: {
              400: '#FBBF24',
              500: '#F59E0B',
              600: '#D97706',
              700: '#B45309',
            },
          },
        },
      },
    };
  </script>
</head>
<body class="bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 font-sans min-h-screen">

  {# Mobile menu overlay #}
  <div id="mobile-menu" class="hidden fixed inset-0 z-40 bg-white dark:bg-slate-900 p-6 md:hidden">
    <button onclick="document.getElementById('mobile-menu').classList.add('hidden')" class="mb-6 text-slate-500">✕ Close</button>
    <nav class="flex flex-col gap-4 text-lg font-semibold">
      <a href="{% url 'website:landing' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">Home</a>
      <a href="{% url 'website:services' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">Services</a>
      <a href="{% url 'website:contact' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">Contact</a>
      {% if user.is_authenticated %}
        <a href="{% url 'website:inquiry_mine' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">My Inquiries</a>
        <a href="{% url 'account_logout' %}" class="text-slate-500">Sign out</a>
      {% else %}
        <a href="{% url 'account_login' %}" class="text-slate-700 dark:text-slate-200 hover:text-primary-500">Sign in with Google</a>
      {% endif %}
    </nav>
  </div>

  {# Top nav #}
  <header class="sticky top-0 z-30 bg-white dark:bg-slate-900 border-b border-slate-100 dark:border-slate-800">
    <div class="max-w-5xl mx-auto px-4 h-16 flex items-center justify-between gap-4">

      {# Logo #}
      <a href="{% url 'website:landing' %}" class="font-bold text-xl text-slate-900 dark:text-white font-sans">
        A5<span class="text-primary-500">·</span>Services
      </a>

      {# Desktop nav links #}
      <nav class="hidden md:flex items-center gap-6 text-sm font-semibold">
        <a href="{% url 'website:services' %}" class="text-slate-600 dark:text-slate-300 hover:text-primary-500 transition-colors">Services</a>
        <a href="{% url 'website:contact' %}" class="text-slate-600 dark:text-slate-300 hover:text-primary-500 transition-colors">Contact</a>
      </nav>

      {# Right actions #}
      <div class="flex items-center gap-3">
        {# Dark mode toggle #}
        <button id="theme-toggle" aria-label="Toggle dark mode"
          class="w-8 h-8 flex items-center justify-center rounded-full text-slate-400 hover:text-primary-500 transition-colors">
          <span class="icon-sun hidden text-lg">☀️</span>
          <span class="icon-moon text-lg">🌙</span>
        </button>

        {% if user.is_authenticated %}
          <a href="{% url 'website:inquiry_mine' %}" class="hidden md:inline text-sm text-slate-600 dark:text-slate-300 hover:text-primary-500">My Inquiries</a>
          <a href="{% url 'account_logout' %}" class="hidden md:inline text-sm text-slate-400 hover:text-slate-600">Sign out</a>
        {% else %}
          <a href="{% url 'account_login' %}" class="hidden md:inline text-sm font-semibold bg-primary-500 hover:bg-primary-600 text-white px-4 py-1.5 rounded-full transition-colors">Sign in</a>
        {% endif %}

        {# Mobile hamburger #}
        <button onclick="document.getElementById('mobile-menu').classList.remove('hidden')"
          class="md:hidden w-8 h-8 flex items-center justify-center text-slate-500">
          ☰
        </button>
      </div>
    </div>
  </header>

  <main>{% block content %}{% endblock %}</main>

  <footer class="border-t border-slate-100 dark:border-slate-800 mt-16 py-8">
    <div class="max-w-5xl mx-auto px-4 text-center text-sm text-slate-400">
      &copy; {% now "Y" %} A5 Services — Tent Rentals &amp; Printing Services
    </div>
  </footer>

  <script src="{% static 'js/theme.js' %}"></script>
</body>
</html>
```

- [ ] **Step 2: Rewrite `website/templates/website/landing.html`**

Replace the entire file:

```html
{% extends 'website/base.html' %}
{% block title %}A5 Services — Tent Rentals & Printing{% endblock %}
{% block content %}

{# Hero #}
<section class="bg-gradient-to-b from-amber-50 to-white dark:from-slate-800 dark:to-slate-900 py-20 px-4">
  <div class="max-w-3xl mx-auto text-center">
    <h1 class="font-serif text-4xl md:text-5xl font-bold text-slate-900 dark:text-white mb-4">
      Tent Rentals &amp; Printing Services
    </h1>
    <p class="text-lg text-slate-600 dark:text-slate-300 mb-6">
      Quality services for your events, celebrations, and business needs.
    </p>

    {# Staff availability badge #}
    <div class="inline-flex items-center gap-2 mb-8 px-4 py-1.5 rounded-full text-sm font-semibold
      {% if staff_available %}bg-amber-100 text-amber-700{% else %}bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-400{% endif %}">
      {% if staff_available %}
        <span class="w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
        We're available!
      {% else %}
        <span class="w-2 h-2 rounded-full bg-slate-400"></span>
        Leave a message
      {% endif %}
    </div>

    <div class="flex flex-col sm:flex-row gap-3 justify-center">
      <a href="{% url 'website:services' %}"
        class="bg-primary-500 hover:bg-primary-600 text-white font-semibold px-6 py-3 rounded-xl transition-colors">
        View Our Services
      </a>
      <a href="{% url 'website:contact' %}"
        class="border border-slate-300 dark:border-slate-600 text-slate-700 dark:text-slate-200 font-semibold px-6 py-3 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors">
        Send an Inquiry
      </a>
    </div>
  </div>
</section>

{# Service preview cards #}
<section class="max-w-5xl mx-auto px-4 py-16">
  <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
    <div class="bg-slate-50 dark:bg-slate-800 rounded-2xl p-6">
      <div class="text-3xl mb-3">🏕️</div>
      <h3 class="font-bold text-slate-900 dark:text-white mb-2">Tent Rental</h3>
      <p class="text-slate-500 dark:text-slate-400 text-sm">All sizes for events, fiestas, and gatherings. Delivered and set up.</p>
    </div>
    <div class="bg-slate-50 dark:bg-slate-800 rounded-2xl p-6">
      <div class="text-3xl mb-3">🖨️</div>
      <h3 class="font-bold text-slate-900 dark:text-white mb-2">Printing Services</h3>
      <p class="text-slate-500 dark:text-slate-400 text-sm">Paper, IDs, stickers, shirts, mugs, and more — color or black &amp; white.</p>
    </div>
    <div class="bg-slate-50 dark:bg-slate-800 rounded-2xl p-6">
      <div class="text-3xl mb-3">⚡</div>
      <h3 class="font-bold text-slate-900 dark:text-white mb-2">Fast Turnaround</h3>
      <p class="text-slate-500 dark:text-slate-400 text-sm">Same-day printing available. Tent delivery on your schedule.</p>
    </div>
  </div>
</section>

{% endblock %}
```

- [ ] **Step 3: Rewrite `website/templates/website/services.html`**

Replace the entire file:

```html
{% extends 'website/base.html' %}
{% block title %}Services — A5 Services{% endblock %}
{% block content %}
<div class="max-w-5xl mx-auto px-4 py-12">
  <h1 class="font-serif text-3xl font-bold text-slate-900 dark:text-white mb-2">Our Services</h1>
  <p class="text-slate-500 dark:text-slate-400 mb-10">Current pricing. All prices in Philippine Peso (₱).</p>

  {# Printing — tabbed by category #}
  <section class="mb-14">
    <h2 class="text-xl font-bold text-slate-800 dark:text-slate-200 mb-4">Printing Services</h2>

    {% if printing_services %}
    {# Tab bar #}
    <div class="flex gap-1 border-b border-slate-200 dark:border-slate-700 mb-6 overflow-x-auto" id="print-tabs">
      {% for service in printing_services %}
      <button onclick="showTab('tab-{{ forloop.counter }}')"
        class="tab-btn px-4 py-2 text-sm font-semibold whitespace-nowrap border-b-2 transition-colors
               {% if forloop.first %}border-primary-500 text-primary-600 dark:text-primary-400{% else %}border-transparent text-slate-500 hover:text-slate-700 dark:hover:text-slate-300{% endif %}"
        data-tab="tab-{{ forloop.counter }}">
        {{ service.name }}
      </button>
      {% endfor %}
    </div>

    {# Tab panels #}
    {% for service in printing_services %}
    <div id="tab-{{ forloop.counter }}" class="tab-panel {% if not forloop.first %}hidden{% endif %}">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <table class="w-full text-sm">
          <thead class="bg-slate-50 dark:bg-slate-700">
            <tr>
              <th class="text-left p-3 text-slate-600 dark:text-slate-300">Variant</th>
              <th class="text-right p-3 text-slate-600 dark:text-slate-300">Price</th>
              <th class="text-right p-3 text-slate-600 dark:text-slate-300">Unit</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
            {% for variant in service.variants.all %}
            <tr class="hover:bg-slate-50 dark:hover:bg-slate-750">
              <td class="p-3 text-slate-800 dark:text-slate-200">
                {{ variant.label }}
                {% if variant.pricing_tiers.exists %}
                  <span class="ml-2 text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full font-semibold">Volume discount</span>
                {% endif %}
              </td>
              <td class="p-3 text-right font-semibold text-slate-900 dark:text-white">&#8369;{{ variant.unit_price|floatformat:2 }}</td>
              <td class="p-3 text-right text-slate-500">{{ service.get_unit_display }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
    {% endfor %}

    {% else %}
    <p class="text-slate-400">No printing services listed yet.</p>
    {% endif %}
  </section>

  {# Tent rentals — card grid #}
  <section>
    <h2 class="text-xl font-bold text-slate-800 dark:text-slate-200 mb-4">Tent Rentals</h2>
    {% if tent_types %}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {% for tt in tent_types %}
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-sm p-5 border border-slate-100 dark:border-slate-700">
        <h3 class="font-bold text-slate-900 dark:text-white mb-1">{{ tt.name }}</h3>
        <p class="text-2xl font-bold text-primary-600 dark:text-primary-400 mb-2">&#8369;{{ tt.default_daily_rate|floatformat:2 }}<span class="text-sm font-normal text-slate-400">/day</span></p>
        <span class="text-xs bg-slate-100 dark:bg-slate-700 text-slate-500 dark:text-slate-300 px-2 py-1 rounded-full">
          Deposit: &#8369;{{ tt.default_deposit|floatformat:2 }}
        </span>
      </div>
      {% endfor %}
    </div>
    {% else %}
    <p class="text-slate-400">No tent types listed yet.</p>
    {% endif %}
  </section>
</div>

<script>
function showTab(id) {
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.add('hidden'));
  document.querySelectorAll('.tab-btn').forEach(b => {
    b.classList.remove('border-primary-500','text-primary-600','dark:text-primary-400');
    b.classList.add('border-transparent','text-slate-500');
  });
  document.getElementById(id).classList.remove('hidden');
  const btn = document.querySelector('[data-tab="' + id + '"]');
  btn.classList.add('border-primary-500','text-primary-600');
  btn.classList.remove('border-transparent','text-slate-500');
}
</script>
{% endblock %}
```

- [ ] **Step 4: Rewrite `website/templates/website/contact.html`**

Replace the entire file (honeypot field added; time-based honeypot JS populates `form_loaded_at`):

```html
{% extends 'website/base.html' %}
{% block title %}Contact — A5 Services{% endblock %}
{% block content %}
<div class="max-w-5xl mx-auto px-4 py-12">
  <h1 class="font-serif text-3xl font-bold text-slate-900 dark:text-white mb-2">Get in Touch</h1>
  <p class="text-slate-500 dark:text-slate-400 mb-10">Send us an inquiry and we'll get back to you shortly.</p>

  <div class="grid grid-cols-1 md:grid-cols-5 gap-8">

    {# Inquiry form — 3 cols #}
    <div class="md:col-span-3">
      <form method="post" class="space-y-5">
        {% csrf_token %}

        {# Time-based honeypot — JS populates on load #}
        <input type="hidden" name="form_loaded_at" id="form_loaded_at">

        {# Invisible honeypot trap #}
        <div style="display:none" aria-hidden="true">
          {{ form.website }}
        </div>

        {% for field in form %}
          {% if field.name != 'website' %}
          <div>
            <label for="{{ field.id_for_label }}" class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">
              {{ field.label }}{% if field.field.required %} <span class="text-primary-500">*</span>{% endif %}
            </label>
            {{ field }}
            {% if field.errors %}
              <p class="mt-1 text-sm text-red-500">{{ field.errors.0 }}</p>
            {% endif %}
          </div>
          {% endif %}
        {% endfor %}

        <button type="submit"
          class="w-full bg-primary-500 hover:bg-primary-600 text-white font-bold py-3 rounded-xl transition-colors">
          Send Inquiry
        </button>
      </form>
    </div>

    {# Info sidebar — 2 cols #}
    <div class="md:col-span-2 space-y-6">
      <div class="bg-amber-50 dark:bg-slate-800 rounded-2xl p-5">
        <h3 class="font-bold text-slate-900 dark:text-white mb-3">Why A5 Services?</h3>
        <ul class="space-y-2 text-sm text-slate-600 dark:text-slate-300">
          <li>✅ Affordable rates for all budgets</li>
          <li>✅ Reliable delivery and setup</li>
          <li>✅ Same-day printing available</li>
          <li>✅ Friendly, local service</li>
        </ul>
      </div>
      <div class="bg-slate-50 dark:bg-slate-800 rounded-2xl p-5">
        <h3 class="font-bold text-slate-900 dark:text-white mb-2">Business Hours</h3>
        <p class="text-sm text-slate-600 dark:text-slate-300">Mon–Sat, 8am–6pm</p>
      </div>
    </div>

  </div>
</div>

<script>
  document.getElementById('form_loaded_at').value = Date.now();

  {# Style the form fields #}
  document.querySelectorAll('input[type=text], input[type=email], input[type=tel], textarea, select').forEach(function(el) {
    el.classList.add(
      'w-full','border','border-slate-200','dark:border-slate-600',
      'rounded-xl','px-4','py-2.5','text-sm',
      'bg-white','dark:bg-slate-800',
      'text-slate-900','dark:text-slate-100',
      'focus:outline-none','focus:ring-2','focus:ring-primary-400',
      'transition'
    );
  });
  document.querySelectorAll('textarea').forEach(function(el) {
    el.rows = 5;
  });
</script>
{% endblock %}
```

- [ ] **Step 5: Rewrite `website/templates/website/contact_thanks.html`**

Replace the entire file:

```html
{% extends 'website/base.html' %}
{% block title %}Inquiry Sent — A5 Services{% endblock %}
{% block content %}
<div class="max-w-lg mx-auto px-4 py-20 text-center">
  <div class="w-16 h-16 rounded-full bg-amber-100 flex items-center justify-center text-3xl mx-auto mb-6">✅</div>
  <h1 class="font-serif text-3xl font-bold text-slate-900 dark:text-white mb-3">We've received your inquiry!</h1>
  <p class="text-slate-500 dark:text-slate-400 mb-8">Our team will get back to you within business hours (Mon–Sat, 8am–6pm).</p>
  <a href="{% url 'website:landing' %}"
    class="inline-block bg-primary-500 hover:bg-primary-600 text-white font-semibold px-6 py-3 rounded-xl transition-colors">
    Back to Home
  </a>
</div>
{% endblock %}
```

- [ ] **Step 6: Run tests to confirm nothing broken**

```powershell
python manage.py test website -v 1
```

Expected: all website tests pass.

- [ ] **Step 7: Commit**

```powershell
git add website\templates\
git commit -m "feat(ui): redesign public website — nav, landing, services, contact, thanks"
```

---

## Task 3: Public Website — Customer Inquiry Pages

**UI task — use `/ui-ux-pro-max` + `/emil-design-eng` evaluation.**

**Files:**
- Modify: `website/templates/website/inquiry_mine.html`
- Modify: `website/templates/website/inquiry_mine_detail.html`

- [ ] **Step 1: Rewrite `website/templates/website/inquiry_mine.html`**

Replace the entire file:

```html
{% extends 'website/base.html' %}
{% block title %}My Inquiries — A5 Services{% endblock %}
{% block content %}
<div class="max-w-3xl mx-auto px-4 py-12">
  <h1 class="font-serif text-2xl font-bold text-slate-900 dark:text-white mb-6">My Inquiries</h1>

  {% if inquiries %}
  <div class="space-y-3">
    {% for inq in inquiries %}
    <a href="{% url 'website:inquiry_mine_detail' inq.pk %}"
      class="block bg-white dark:bg-slate-800 rounded-2xl shadow-sm p-5 border border-slate-100 dark:border-slate-700 hover:border-primary-300 transition-colors">
      <div class="flex items-start justify-between gap-3">
        <div>
          <p class="font-semibold text-slate-900 dark:text-white mb-1">{{ inq.subject|default:"Inquiry" }}</p>
          <p class="text-sm text-slate-500 dark:text-slate-400">{{ inq.created_at|date:"M j, Y" }}</p>
        </div>
        {# Status pill #}
        <span class="shrink-0 px-3 py-1 rounded-full text-xs font-semibold
          {% if inq.status == 'new' %}bg-amber-100 text-amber-700
          {% elif inq.status == 'contacted' %}bg-blue-100 text-blue-700
          {% elif inq.status == 'converted' %}bg-green-100 text-green-700
          {% else %}bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-400{% endif %}">
          {{ inq.get_status_display }}
        </span>
      </div>
    </a>
    {% endfor %}
  </div>
  {% else %}
  <div class="text-center py-16 text-slate-400">
    <div class="text-4xl mb-3">📭</div>
    <p>You haven't sent any inquiries yet.</p>
    <a href="{% url 'website:contact' %}" class="mt-4 inline-block text-primary-500 hover:underline font-semibold">Send your first inquiry</a>
  </div>
  {% endif %}
</div>
{% endblock %}
```

- [ ] **Step 2: Rewrite `website/templates/website/inquiry_mine_detail.html`**

Replace the entire file:

```html
{% extends 'website/base.html' %}
{% block title %}Inquiry — A5 Services{% endblock %}
{% block content %}
<div class="max-w-2xl mx-auto px-4 py-12">
  <a href="{% url 'website:inquiry_mine' %}" class="text-sm text-slate-400 hover:text-primary-500 mb-6 inline-block">← Back to inquiries</a>

  <div class="flex items-center justify-between mb-6">
    <h1 class="font-serif text-xl font-bold text-slate-900 dark:text-white">{{ inquiry.subject|default:"Inquiry" }}</h1>
    <span class="px-3 py-1 rounded-full text-xs font-semibold
      {% if inquiry.status == 'new' %}bg-amber-100 text-amber-700
      {% elif inquiry.status == 'contacted' %}bg-blue-100 text-blue-700
      {% elif inquiry.status == 'converted' %}bg-green-100 text-green-700
      {% else %}bg-slate-100 text-slate-500{% endif %}">
      {{ inquiry.get_status_display }}
    </span>
  </div>

  {# Chat thread #}
  <div class="space-y-4 mb-8">
    {# Initial inquiry message #}
    <div class="flex justify-end">
      <div class="max-w-xs md:max-w-sm bg-amber-50 dark:bg-amber-900/20 rounded-2xl rounded-tr-sm px-4 py-3">
        <p class="text-sm text-slate-800 dark:text-slate-200">{{ inquiry.message }}</p>
        <p class="text-xs text-slate-400 mt-1 text-right">{{ inquiry.created_at|date:"M j, H:i" }}</p>
      </div>
    </div>

    {% for reply in replies %}
      {% if reply.author.role == 'customer' %}
      <div class="flex justify-end">
        <div class="max-w-xs md:max-w-sm bg-amber-50 dark:bg-amber-900/20 rounded-2xl rounded-tr-sm px-4 py-3">
          <p class="text-sm text-slate-800 dark:text-slate-200">{{ reply.body }}</p>
          <p class="text-xs text-slate-400 mt-1 text-right">{{ reply.created_at|date:"M j, H:i" }}</p>
        </div>
      </div>
      {% else %}
      <div class="flex justify-start">
        <div class="max-w-xs md:max-w-sm bg-slate-100 dark:bg-slate-700 rounded-2xl rounded-tl-sm px-4 py-3">
          <p class="text-xs font-semibold text-slate-500 mb-1">A5 Services</p>
          <p class="text-sm text-slate-800 dark:text-slate-200">{{ reply.body }}</p>
          <p class="text-xs text-slate-400 mt-1">{{ reply.created_at|date:"M j, H:i" }}</p>
        </div>
      </div>
      {% endif %}
    {% endfor %}
  </div>

  {# Reply form (if customer can reply) #}
  {% if can_reply %}
  <form method="post" class="space-y-3">
    {% csrf_token %}
    <textarea name="body" rows="3" placeholder="Write a reply…"
      class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5 text-sm bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary-400"></textarea>
    <button type="submit"
      class="bg-primary-500 hover:bg-primary-600 text-white font-semibold px-5 py-2 rounded-xl text-sm transition-colors">
      Send Reply
    </button>
  </form>
  {% endif %}
</div>
{% endblock %}
```

- [ ] **Step 3: Run tests**

```powershell
python manage.py test website -v 1
```

Expected: all website tests pass.

- [ ] **Step 4: Commit**

```powershell
git add website\templates\website\inquiry_mine.html website\templates\website\inquiry_mine_detail.html
git commit -m "feat(ui): redesign customer inquiry history pages with chat bubbles and status pills"
```

---

## Task 4: Admin Sidebar Layout

**UI task — use `/ui-ux-pro-max` + `/emil-design-eng` evaluation.**

**Files:**
- Modify: `core/templates/core/base.html`

- [ ] **Step 1: Read the current `core/templates/core/base.html`** to understand existing nav links before overwriting.

- [ ] **Step 2: Rewrite `core/templates/core/base.html`**

Replace the entire file:

```html
{% load static %}
<!DOCTYPE html>
<html lang="en" class="">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{% block title %}A5 Services Admin{% endblock %}</title>

  {# Prevent dark mode flash #}
  <script>
    const _t = localStorage.getItem('theme') || 'light';
    if (_t === 'dark') document.documentElement.classList.add('dark');
  </script>

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&family=Lora:ital,wght@0,400;0,700;1,400&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{% static 'css/base.css' %}">

  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          fontFamily: {
            sans: ['Plus Jakarta Sans', 'sans-serif'],
            serif: ['Lora', 'serif'],
          },
          colors: {
            primary: {
              400: '#FBBF24',
              500: '#F59E0B',
              600: '#D97706',
              700: '#B45309',
            },
          },
        },
      },
    };
  </script>
</head>
<body class="bg-slate-100 dark:bg-slate-950 font-sans min-h-screen">

  {# Mobile sidebar overlay #}
  <div id="sidebar-overlay" class="hidden fixed inset-0 z-20 bg-black/40 md:hidden" onclick="closeSidebar()"></div>

  {# Sidebar #}
  <aside id="sidebar"
    class="fixed top-0 left-0 h-full w-56 bg-slate-800 dark:bg-slate-900 flex flex-col z-30
           -translate-x-full md:translate-x-0 transition-transform duration-200">

    {# Logo #}
    <div class="px-5 py-4 border-b border-slate-700">
      <span class="font-bold text-white text-lg font-sans">A5<span class="text-amber-400">·</span>Services</span>
    </div>

    {# Nav #}
    <nav class="flex-1 overflow-y-auto py-4 px-3 space-y-1 text-sm">

      <p class="px-2 text-xs uppercase tracking-widest text-slate-500 mb-1 mt-2">Overview</p>
      <a href="{% url 'core:dashboard' %}" class="sidebar-link {% if request.resolver_match.url_name == 'dashboard' %}active{% endif %}">
        📊 Dashboard
      </a>

      <p class="px-2 text-xs uppercase tracking-widest text-slate-500 mb-1 mt-4">Operations</p>
      <a href="{% url 'website:inquiry_list' %}" class="sidebar-link {% if 'inquiry' in request.resolver_match.url_name %}active{% endif %}">
        💬 Inquiries
      </a>

      <p class="px-2 text-xs uppercase tracking-widest text-slate-500 mb-1 mt-4">Reports</p>
      <a href="{% url 'core:report_sales' %}" class="sidebar-link {% if request.resolver_match.url_name == 'report_sales' %}active{% endif %}">
        💰 Sales
      </a>
      <a href="{% url 'core:report_products' %}" class="sidebar-link {% if request.resolver_match.url_name == 'report_products' %}active{% endif %}">
        📦 Products
      </a>
      <a href="{% url 'core:report_staff' %}" class="sidebar-link {% if request.resolver_match.url_name == 'report_staff' %}active{% endif %}">
        👤 Staff
      </a>
      <a href="{% url 'core:report_balances' %}" class="sidebar-link {% if request.resolver_match.url_name == 'report_balances' %}active{% endif %}">
        ⚖️ Balances
      </a>
      <a href="{% url 'core:report_tents' %}" class="sidebar-link {% if request.resolver_match.url_name == 'report_tents' %}active{% endif %}">
        🏕️ Tents
      </a>
      <a href="{% url 'core:report_inquiries' %}" class="sidebar-link {% if request.resolver_match.url_name == 'report_inquiries' %}active{% endif %}">
        📋 Inq. Report
      </a>

      <p class="px-2 text-xs uppercase tracking-widest text-slate-500 mb-1 mt-4">System</p>
      <a href="/admin/" class="sidebar-link">⚙️ Admin Panel</a>

    </nav>

    {# Footer: user + dark mode + logout #}
    <div class="border-t border-slate-700 px-4 py-3 space-y-2 text-sm">
      <p class="text-slate-400 truncate">👤 {{ request.user.username }}</p>
      <button id="theme-toggle" aria-label="Toggle dark mode"
        class="flex items-center gap-2 text-slate-400 hover:text-amber-400 transition-colors w-full text-left">
        <span class="icon-sun hidden">☀️</span>
        <span class="icon-moon">🌙</span>
        <span class="text-xs">Toggle dark mode</span>
      </button>
      <a href="{% url 'account_logout' %}" class="block text-slate-400 hover:text-slate-200 transition-colors">↩ Logout</a>
    </div>
  </aside>

  {# Main wrapper #}
  <div class="md:ml-56 min-h-screen flex flex-col">

    {# Mobile top bar #}
    <div class="md:hidden flex items-center gap-3 bg-slate-800 px-4 py-3">
      <button onclick="openSidebar()" class="text-white text-xl">☰</button>
      <span class="text-white font-bold">A5<span class="text-amber-400">·</span>Services</span>
    </div>

    <main class="flex-1 p-6">{% block content %}{% endblock %}</main>
  </div>

  <style>
    .sidebar-link {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 10px;
      border-radius: 8px;
      color: rgb(148 163 184); /* slate-400 */
      font-weight: 600;
      transition: background 0.15s, color 0.15s;
      border-left: 2px solid transparent;
    }
    .sidebar-link:hover {
      background: rgb(51 65 85 / 0.5);
      color: rgb(226 232 240); /* slate-200 */
    }
    .sidebar-link.active {
      color: rgb(251 191 36); /* amber-400 */
      border-left-color: rgb(251 191 36);
      background: rgb(51 65 85 / 0.3);
    }
  </style>

  <script>
    function openSidebar() {
      document.getElementById('sidebar').classList.remove('-translate-x-full');
      document.getElementById('sidebar-overlay').classList.remove('hidden');
    }
    function closeSidebar() {
      document.getElementById('sidebar').classList.add('-translate-x-full');
      document.getElementById('sidebar-overlay').classList.add('hidden');
    }
  </script>
  <script src="{% static 'js/theme.js' %}"></script>
</body>
</html>
```

- [ ] **Step 3: Run tests — confirm core views still pass**

```powershell
python manage.py test core -v 1
```

Expected: all core tests pass.

- [ ] **Step 4: Commit**

```powershell
git add core\templates\core\base.html
git commit -m "feat(ui): replace top nav with fixed sidebar in admin interface"
```

---

## Task 5: Admin Dashboard + Reports + Login Page

**UI task — use `/ui-ux-pro-max` + `/emil-design-eng` evaluation.**

**Files:**
- Modify: `core/templates/core/dashboard.html`
- Modify: `core/templates/core/report_sales.html` (and all other report templates)
- Create: `templates/registration/login.html`

- [ ] **Step 1: Rewrite `core/templates/core/dashboard.html`**

Replace the entire file:

```html
{% extends 'core/base.html' %}
{% block title %}Dashboard — A5 Services{% endblock %}
{% block content %}
<h1 class="font-serif text-2xl font-bold text-slate-800 dark:text-white mb-6">Dashboard</h1>
<p class="text-sm text-slate-400 mb-6">Today's summary — {{ today|date:"N j, Y" }}</p>

{# Stat tiles — row 1 #}
<div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">

  <div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm p-4 border border-slate-100 dark:border-slate-700">
    <div class="flex items-center gap-2 mb-2">
      <span class="text-amber-500 text-lg">💰</span>
      <p class="text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wide font-semibold">Today's Sales</p>
    </div>
    <p class="text-2xl font-bold text-slate-900 dark:text-white">₱{{ stats.today_total|floatformat:2 }}</p>
  </div>

  <div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm p-4 border border-slate-100 dark:border-slate-700">
    <div class="flex items-center gap-2 mb-2">
      <span class="text-blue-500 text-lg">🏕️</span>
      <p class="text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wide font-semibold">Rental Sales</p>
    </div>
    <p class="text-2xl font-bold text-blue-600 dark:text-blue-400">₱{{ stats.rental_total|floatformat:2 }}</p>
  </div>

  <div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm p-4 border border-slate-100 dark:border-slate-700">
    <div class="flex items-center gap-2 mb-2">
      <span class="text-green-500 text-lg">🖨️</span>
      <p class="text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wide font-semibold">Printing Sales</p>
    </div>
    <p class="text-2xl font-bold text-green-600 dark:text-green-400">₱{{ stats.printing_total|floatformat:2 }}</p>
  </div>

  <div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm p-4 border border-slate-100 dark:border-slate-700">
    <div class="flex items-center gap-2 mb-2">
      <span class="text-yellow-500 text-lg">⏳</span>
      <p class="text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wide font-semibold">Pending Jobs</p>
    </div>
    <p class="text-2xl font-bold text-yellow-600 dark:text-yellow-400">{{ stats.pending_jobs }}</p>
  </div>

</div>

{# Stat tiles — row 2 #}
<div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">

  <div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm p-4 border border-slate-100 dark:border-slate-700">
    <div class="flex items-center gap-2 mb-2">
      <span class="text-orange-500 text-lg">🏕️</span>
      <p class="text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wide font-semibold">Tents Out</p>
    </div>
    <p class="text-2xl font-bold text-orange-600 dark:text-orange-400">{{ stats.tents_out }}</p>
  </div>

  <div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm p-4 border border-slate-100 dark:border-slate-700">
    <div class="flex items-center gap-2 mb-2">
      <span class="text-purple-500 text-lg">💬</span>
      <p class="text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wide font-semibold">Open Inquiries</p>
    </div>
    <p class="text-2xl font-bold text-purple-600 dark:text-purple-400">
      <a href="{% url 'website:inquiry_list' %}?status=new" class="hover:underline">{{ stats.open_inquiries }}</a>
    </p>
  </div>

</div>

{# Recent activity #}
<div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 p-5">
  <h2 class="text-sm font-bold text-slate-700 dark:text-slate-300 mb-4 uppercase tracking-wide">Recent Activity</h2>
  {% if stats.recent_activity %}
  <ul class="space-y-3">
    {% for log in stats.recent_activity %}
    <li class="flex items-start justify-between gap-4 border-b border-slate-50 dark:border-slate-700 pb-3 last:border-0 last:pb-0">
      <div class="flex items-start gap-3">
        <div class="w-1.5 h-1.5 mt-2 rounded-full bg-amber-400 shrink-0"></div>
        <span class="text-sm text-slate-700 dark:text-slate-300">
          {{ log.action }}{% if log.detail %} — <span class="text-slate-500">{{ log.detail|truncatechars:60 }}</span>{% endif %}
        </span>
      </div>
      <span class="text-xs text-slate-400 whitespace-nowrap shrink-0">{{ log.timestamp|date:"M j, H:i" }}{% if log.user %} · {{ log.user.username }}{% endif %}</span>
    </li>
    {% endfor %}
  </ul>
  {% else %}
  <p class="text-sm text-slate-400">No recent activity.</p>
  {% endif %}
</div>

{% endblock %}
```

- [ ] **Step 2: Update all report templates with consistent header pattern**

For each of the 6 report templates (`report_sales.html`, `report_products.html`, `report_staff.html`, `report_balances.html`, `report_tents.html`, `report_inquiries.html`):

Add the following header block at the top of each report's `{% block content %}`, replacing any existing `<h1>` + date filter form. The implementer should read each file first and adapt — the exact internal table markup stays the same; only the outer wrapper changes.

Pattern to apply to each report:

```html
{% extends 'core/base.html' %}
{% block title %}[Report Name] — A5 Services{% endblock %}
{% block content %}

<div class="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
  <h1 class="font-serif text-2xl font-bold text-slate-800 dark:text-white">[Report Name]</h1>
  <form method="get" class="flex items-center gap-2 text-sm">
    <input type="date" name="date_from" value="{{ date_from }}"
      class="border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-1.5 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-primary-400">
    <span class="text-slate-400">→</span>
    <input type="date" name="date_to" value="{{ date_to }}"
      class="border border-slate-200 dark:border-slate-600 rounded-lg px-3 py-1.5 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-primary-400">
    <button type="submit"
      class="bg-primary-500 hover:bg-primary-600 text-white px-4 py-1.5 rounded-lg font-semibold transition-colors">
      Filter
    </button>
    <a href="?{{ export_url|default:'' }}&export=csv"
      class="border border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 px-3 py-1.5 rounded-lg hover:bg-slate-50 dark:hover:bg-slate-700 transition-colors">
      Export CSV ↓
    </a>
  </form>
</div>

{# Wrap the existing table in: #}
<div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 overflow-hidden">
  <div class="overflow-x-auto">
    <table class="w-full text-sm">
      <thead class="bg-slate-50 dark:bg-slate-700 sticky top-0">
        {# existing thead rows #}
      </thead>
      <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
        {# existing tbody rows — add hover:bg-slate-50 dark:hover:bg-slate-750 to each tr #}
        {# number columns: add text-right font-mono #}
      </tbody>
    </table>
  </div>
</div>

{% endblock %}
```

- [ ] **Step 3: Create `templates/registration/login.html`**

```html
{% load static %}
<!DOCTYPE html>
<html lang="en" class="">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sign In — A5 Services</title>

  <script>
    const _t = localStorage.getItem('theme') || 'light';
    if (_t === 'dark') document.documentElement.classList.add('dark');
  </script>

  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&family=Lora:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{% static 'css/base.css' %}">

  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: { extend: { fontFamily: { sans: ['Plus Jakarta Sans', 'sans-serif'] } } }
    };
  </script>
</head>
<body class="min-h-screen bg-slate-100 dark:bg-slate-900 font-sans flex items-center justify-center px-4">

  <div class="w-full max-w-sm bg-white dark:bg-slate-800 rounded-2xl shadow-lg p-8">
    {# Logo #}
    <div class="text-center mb-8">
      <span class="font-bold text-2xl text-slate-900 dark:text-white">A5<span class="text-amber-500">·</span>Services</span>
      <p class="text-sm text-slate-400 mt-1">Staff sign in</p>
    </div>

    {% if form.errors %}
    <div class="mb-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-xl px-4 py-3 text-sm text-red-600 dark:text-red-400">
      Invalid username or password.
    </div>
    {% endif %}

    <form method="post" class="space-y-4">
      {% csrf_token %}
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">Username</label>
        <input type="text" name="username" autofocus
          class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5 bg-white dark:bg-slate-700 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-amber-400">
      </div>
      <div>
        <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">Password</label>
        <input type="password" name="password"
          class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5 bg-white dark:bg-slate-700 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-amber-400">
      </div>
      <input type="hidden" name="next" value="{{ next }}">
      <button type="submit"
        class="w-full bg-amber-500 hover:bg-amber-600 text-white font-bold py-2.5 rounded-xl transition-colors">
        Sign In
      </button>
    </form>

    {% if SOCIALACCOUNT_PROVIDERS %}
    <div class="mt-6 text-center">
      <a href="{% url 'socialaccount_signup' %}" class="text-sm text-slate-500 hover:text-amber-500 transition-colors">
        Sign in with Google →
      </a>
    </div>
    {% endif %}
  </div>

  <script src="{% static 'js/theme.js' %}"></script>
</body>
</html>
```

- [ ] **Step 4: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: 231 tests pass.

- [ ] **Step 5: Commit**

```powershell
git add core\templates\ templates\
git commit -m "feat(ui): redesign admin dashboard, report pages, and login page"
```

---

## Task 6: Admin Inquiry List + Detail (staff views)

**UI task — use `/ui-ux-pro-max` + `/emil-design-eng` evaluation.**

**Files:**
- Modify: `website/templates/website/inquiry_list.html`
- Modify: `website/templates/website/inquiry_detail.html`

- [ ] **Step 1: Read existing `website/templates/website/inquiry_list.html` and `inquiry_detail.html`** to understand current URL names and context variables before rewriting.

- [ ] **Step 2: Rewrite `website/templates/website/inquiry_list.html`**

Replace the entire file (extend `core/base.html` for the sidebar):

```html
{% extends 'core/base.html' %}
{% block title %}Inquiries — A5 Services{% endblock %}
{% block content %}

<div class="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
  <h1 class="font-serif text-2xl font-bold text-slate-800 dark:text-white">Inquiries</h1>
</div>

{# Status tab bar #}
<div class="flex gap-1 border-b border-slate-200 dark:border-slate-700 mb-6 overflow-x-auto">
  {% for label, value in status_tabs %}
  <a href="?status={{ value }}"
    class="px-4 py-2 text-sm font-semibold whitespace-nowrap border-b-2 transition-colors
      {% if current_status == value %}border-amber-500 text-amber-600 dark:text-amber-400{% else %}border-transparent text-slate-500 hover:text-slate-700 dark:hover:text-slate-300{% endif %}">
    {{ label }}
  </a>
  {% endfor %}
</div>

{# Inquiry rows #}
{% if inquiries %}
<div class="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 divide-y divide-slate-100 dark:divide-slate-700">
  {% for inq in inquiries %}
  <a href="{% url 'website:inquiry_detail' inq.pk %}"
    class="flex items-start justify-between gap-4 p-4 hover:bg-slate-50 dark:hover:bg-slate-750 transition-colors">
    <div class="flex-1 min-w-0">
      <p class="font-semibold text-slate-900 dark:text-white truncate">{{ inq.name }}</p>
      <p class="text-sm text-slate-500 dark:text-slate-400 truncate mt-0.5">{{ inq.subject|default:inq.message|truncatechars:60 }}</p>
      <p class="text-xs text-slate-400 mt-1">{{ inq.created_at|date:"M j, Y · H:i" }}</p>
    </div>
    <span class="shrink-0 px-3 py-1 rounded-full text-xs font-semibold
      {% if inq.status == 'new' %}bg-amber-100 text-amber-700
      {% elif inq.status == 'contacted' %}bg-blue-100 text-blue-700
      {% elif inq.status == 'converted' %}bg-green-100 text-green-700
      {% else %}bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-400{% endif %}">
      {{ inq.get_status_display }}
    </span>
  </a>
  {% endfor %}
</div>
{% else %}
<div class="text-center py-16 text-slate-400">
  <div class="text-4xl mb-3">📭</div>
  <p>No inquiries in this status.</p>
</div>
{% endif %}

{% endblock %}
```

- [ ] **Step 3: Update `website/views.py` inquiry_list view** to pass `status_tabs` and `current_status` context:

In the `inquiry_list` view function, add to the context dictionary:

```python
STATUS_TABS = [
    ('All', ''),
    ('New', 'new'),
    ('Contacted', 'contacted'),
    ('Converted', 'converted'),
    ('Closed', 'closed'),
]
context['status_tabs'] = STATUS_TABS
context['current_status'] = request.GET.get('status', '')
```

- [ ] **Step 4: Rewrite `website/templates/website/inquiry_detail.html`** (staff view):

Replace the entire file:

```html
{% extends 'core/base.html' %}
{% block title %}Inquiry #{{ inquiry.pk }} — A5 Services{% endblock %}
{% block content %}

<div class="max-w-3xl">

  <a href="{% url 'website:inquiry_list' %}" class="text-sm text-slate-400 hover:text-amber-500 mb-4 inline-block">← Back to inquiries</a>

  {# Header row #}
  <div class="flex flex-wrap items-start justify-between gap-4 mb-6">
    <div>
      <h1 class="font-serif text-xl font-bold text-slate-900 dark:text-white">{{ inquiry.name }}</h1>
      <p class="text-sm text-slate-500">{{ inquiry.email }} · {{ inquiry.phone }} · {{ inquiry.created_at|date:"M j, Y H:i" }}</p>
    </div>

    {# Status pill group #}
    <form method="post" class="flex gap-2 flex-wrap">
      {% csrf_token %}
      {% for value, label in status_choices %}
      <button type="submit" name="status" value="{{ value }}"
        class="px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors
          {% if inquiry.status == value %}
            {% if value == 'new' %}bg-amber-100 border-amber-300 text-amber-700
            {% elif value == 'contacted' %}bg-blue-100 border-blue-300 text-blue-700
            {% elif value == 'converted' %}bg-green-100 border-green-300 text-green-700
            {% else %}bg-slate-100 border-slate-300 text-slate-600{% endif %}
          {% else %}
            border-slate-200 dark:border-slate-600 text-slate-400 hover:border-slate-400
          {% endif %}">
        {{ label }}
      </button>
      {% endfor %}
    </form>
  </div>

  {# Chat thread #}
  <div class="space-y-4 mb-8">
    {# Initial inquiry #}
    <div class="flex justify-start">
      <div class="max-w-sm bg-slate-100 dark:bg-slate-700 rounded-2xl rounded-tl-sm px-4 py-3">
        <p class="text-xs font-semibold text-slate-500 mb-1">{{ inquiry.name }} (customer)</p>
        <p class="text-sm text-slate-800 dark:text-slate-200">{{ inquiry.message }}</p>
        <p class="text-xs text-slate-400 mt-1">{{ inquiry.created_at|date:"M j, H:i" }}</p>
      </div>
    </div>

    {% for reply in replies %}
      {% if reply.author.role == 'customer' %}
      <div class="flex justify-start">
        <div class="max-w-sm bg-slate-100 dark:bg-slate-700 rounded-2xl rounded-tl-sm px-4 py-3">
          <p class="text-xs font-semibold text-slate-500 mb-1">{{ reply.author.username }}</p>
          <p class="text-sm text-slate-800 dark:text-slate-200">{{ reply.body }}</p>
          <p class="text-xs text-slate-400 mt-1">{{ reply.created_at|date:"M j, H:i" }}</p>
        </div>
      </div>
      {% else %}
      <div class="flex justify-end">
        <div class="max-w-sm bg-amber-50 dark:bg-amber-900/20 rounded-2xl rounded-tr-sm px-4 py-3">
          <p class="text-xs font-semibold text-amber-600 mb-1 text-right">{{ reply.author.username }} (staff)</p>
          <p class="text-sm text-slate-800 dark:text-slate-200 text-right">{{ reply.body }}</p>
          <p class="text-xs text-slate-400 mt-1 text-right">{{ reply.created_at|date:"M j, H:i" }}</p>
        </div>
      </div>
      {% endif %}
    {% endfor %}
  </div>

  {# Staff reply form #}
  <div class="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-4">
    <form method="post" action="{% url 'website:inquiry_reply' inquiry.pk %}">
      {% csrf_token %}
      <label class="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Reply to customer</label>
      <textarea name="body" rows="4" placeholder="Write your reply…"
        class="w-full border border-slate-200 dark:border-slate-600 rounded-xl px-4 py-2.5 text-sm bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary-400 mb-3"></textarea>
      <button type="submit"
        class="bg-amber-500 hover:bg-amber-600 text-white font-semibold px-5 py-2 rounded-xl text-sm transition-colors">
        Send Reply
      </button>
    </form>
  </div>

</div>
{% endblock %}
```

- [ ] **Step 5: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: 231 tests pass.

- [ ] **Step 6: Commit**

```powershell
git add website\templates\website\inquiry_list.html website\templates\website\inquiry_detail.html website\views.py
git commit -m "feat(ui): redesign staff inquiry list (tab bar) and detail (chat bubbles + pill status)"
```

---

## Task 7: Receipt PDF View + Template

**Files:**
- Modify: `requirements.txt` — add `weasyprint`
- Create: `core/services.py`
- Modify: `core/views.py` — add `staff_or_admin_required`, `receipt_pdf` view
- Modify: `core/urls.py` — add receipt PDF URL
- Create: `core/templates/core/receipt_pdf.html`

- [ ] **Step 1: Add weasyprint to requirements.txt**

Append to `requirements.txt`:
```
weasyprint
```

Install it:
```powershell
.\venv\Scripts\Activate.ps1
pip install weasyprint
```

- [ ] **Step 2: Create `core/services.py`**

```python
"""
Core service layer — PDF generation and email delivery for receipts.
"""
import io
from django.conf import settings
from django.template.loader import render_to_string
from django.core.mail import EmailMessage


def generate_receipt_pdf(receipt):
    """Render receipt_pdf.html through WeasyPrint and return raw PDF bytes."""
    import weasyprint  # imported here so tests can mock before import resolution

    context = {
        'receipt': receipt,
        'transaction': receipt.transaction,
        'customer': receipt.transaction.customer,
        'business_name': settings.BUSINESS_NAME,
        'business_address': settings.BUSINESS_ADDRESS,
        'business_phone': settings.BUSINESS_PHONE,
        'business_email': settings.BUSINESS_EMAIL,
    }

    # Attach rental or printing line items
    try:
        rental_order = receipt.transaction.rental_order
        context['rental_order'] = rental_order
        context['line_items'] = rental_order.line_items.select_related('tent_type')
    except Exception:
        context['rental_order'] = None
        context['line_items'] = []

    try:
        print_job = receipt.transaction.print_job
        context['print_job'] = print_job
        context['print_items'] = print_job.items.select_related('variant')
    except Exception:
        context['print_job'] = None
        context['print_items'] = []

    html_string = render_to_string('core/receipt_pdf.html', context)
    pdf_file = weasyprint.HTML(string=html_string).write_pdf()
    return pdf_file


def send_receipt_email(receipt):
    """Generate receipt PDF and email it to the customer."""
    pdf_bytes = generate_receipt_pdf(receipt)
    email = EmailMessage(
        subject=f"Your receipt from {settings.BUSINESS_NAME} — {receipt.receipt_number}",
        body=(
            f"Dear {receipt.transaction.customer.name},\n\n"
            "Please find your receipt attached.\n\n"
            f"Thank you for choosing {settings.BUSINESS_NAME}!"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[receipt.transaction.customer.email],
    )
    email.attach(
        f"receipt-{receipt.receipt_number}.pdf",
        pdf_bytes,
        "application/pdf",
    )
    email.send(fail_silently=True)
```

- [ ] **Step 3: Add `staff_or_admin_required` decorator and `receipt_pdf` view to `core/views.py`**

After the existing `admin_required` decorator definition, add:

```python
def staff_or_admin_required(view_func):
    """Allow access to staff and admin roles. Unauthenticated → login. Customer → 403."""
    from functools import wraps
    from django.shortcuts import redirect
    from django.core.exceptions import PermissionDenied

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.conf import settings as django_settings
            return redirect(f"{django_settings.LOGIN_URL}?next={request.path}")
        if request.user.role not in ('staff', 'admin'):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return wrapper
```

At the bottom of `core/views.py`, add:

```python
@staff_or_admin_required
def receipt_pdf(request, receipt_number):
    """Serve a receipt as a PDF. ?download=1 triggers file download."""
    import weasyprint
    from .models import Receipt
    from .services import generate_receipt_pdf

    receipt = get_object_or_404(Receipt, receipt_number=receipt_number)
    pdf_bytes = generate_receipt_pdf(receipt)

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    if request.GET.get('download'):
        response['Content-Disposition'] = f'attachment; filename="receipt-{receipt_number}.pdf"'
    else:
        response['Content-Disposition'] = f'inline; filename="receipt-{receipt_number}.pdf"'
    return response
```

Ensure `get_object_or_404` and `HttpResponse` are already imported (they should be). If not, add them to the existing import block at the top of `core/views.py`.

- [ ] **Step 4: Add URL to `core/urls.py`**

Add to the `urlpatterns` list in `core/urls.py`:

```python
path('receipts/<str:receipt_number>/pdf/', views.receipt_pdf, name='receipt_pdf'),
```

- [ ] **Step 5: Create `core/templates/core/receipt_pdf.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,400;0,700;1,400&family=Plus+Jakarta+Sans:wght@400;600;700&display=swap');

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: 'Plus Jakarta Sans', sans-serif;
      font-size: 11pt;
      color: #1E293B;
      background: white;
      width: 210mm;
    }

    .half {
      padding: 20mm 18mm;
      min-height: 145mm;
    }

    .tear-line {
      border-top: 2px dashed #CBD5E1;
      margin: 0 18mm;
      position: relative;
    }
    .tear-line::before {
      content: "— CUSTOMER COPY —";
      position: absolute;
      top: -9px;
      left: 50%;
      transform: translateX(-50%);
      background: white;
      padding: 0 12px;
      font-size: 8pt;
      color: #94A3B8;
      font-family: 'Plus Jakarta Sans', sans-serif;
      letter-spacing: 0.08em;
    }

    .logo {
      font-family: 'Lora', serif;
      font-weight: 700;
      font-size: 18pt;
      color: #1E293B;
    }
    .logo span { color: #F59E0B; }

    .receipt-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      margin-bottom: 12pt;
    }

    .meta { font-size: 9pt; color: #64748B; line-height: 1.6; }
    .meta strong { color: #1E293B; }

    .customer-row {
      background: #F8FAFC;
      border: 1px solid #E2E8F0;
      border-radius: 8px;
      padding: 8pt 12pt;
      margin-bottom: 12pt;
      font-size: 10pt;
    }

    table { width: 100%; border-collapse: collapse; margin-bottom: 12pt; }
    thead th {
      text-align: left;
      font-size: 8.5pt;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #64748B;
      border-bottom: 1px solid #E2E8F0;
      padding: 4pt 0;
    }
    thead th.right { text-align: right; }
    tbody td { padding: 5pt 0; font-size: 10pt; border-bottom: 1px solid #F1F5F9; }
    tbody td.right { text-align: right; }

    .totals { text-align: right; font-size: 10pt; }
    .totals .total-row { font-weight: 700; font-size: 12pt; color: #1E293B; }

    .amber-box {
      background: #FEF3C7;
      border: 1px solid #F59E0B;
      border-radius: 8px;
      padding: 8pt 12pt;
      font-size: 9.5pt;
      color: #92400E;
      margin-top: 10pt;
    }

    .thankyou {
      font-family: 'Lora', serif;
      font-style: italic;
      font-size: 11pt;
      color: #64748B;
      text-align: center;
      margin-top: 12pt;
    }
  </style>
</head>
<body>

{# ===== BUSINESS COPY ===== #}
<div class="half">
  <div class="receipt-header">
    <div>
      <div class="logo">{{ business_name|upper }}<span>·</span></div>
      <div class="meta" style="margin-top:4pt">
        {{ business_address }}<br>
        {{ business_phone }} · {{ business_email }}
      </div>
    </div>
    <div class="meta" style="text-align:right">
      <strong>Receipt #{{ receipt.receipt_number }}</strong><br>
      Date: {{ receipt.issued_at|date:"N j, Y" }}<br>
      {% if transaction.created_by %}Staff: {{ transaction.created_by.username }}{% endif %}
    </div>
  </div>

  <div class="customer-row">
    <strong>Customer:</strong> {{ customer.name }}
    {% if customer.phone %} &nbsp;|&nbsp; {{ customer.phone }}{% endif %}
    {% if customer.email %} &nbsp;|&nbsp; {{ customer.email }}{% endif %}
  </div>

  <table>
    <thead>
      <tr>
        <th>Item</th>
        <th class="right">Qty</th>
        <th class="right">Unit Price</th>
        <th class="right">Total</th>
      </tr>
    </thead>
    <tbody>
      {% for item in line_items %}
      <tr>
        <td>{{ item.tent_type.name }}{% if rental_order %} ({{ rental_order.date_out|date:"M j" }}–{{ rental_order.date_due|date:"M j" }}){% endif %}</td>
        <td class="right">{{ item.quantity }}</td>
        <td class="right">₱{{ item.unit_price|floatformat:2 }}</td>
        <td class="right">₱{{ item.line_total|floatformat:2 }}</td>
      </tr>
      {% endfor %}
      {% for item in print_items %}
      <tr>
        <td>{{ item.variant.label }}</td>
        <td class="right">{{ item.quantity }}</td>
        <td class="right">₱{{ item.unit_price|floatformat:2 }}</td>
        <td class="right">₱{{ item.line_total|floatformat:2 }}</td>
      </tr>
      {% endfor %}
    </tbody>
  </table>

  <div class="totals">
    <div>Subtotal: ₱{{ transaction.subtotal|floatformat:2 }}</div>
    {% if transaction.discount_amount %}
    <div>Discount: −₱{{ transaction.discount_amount|floatformat:2 }}</div>
    {% endif %}
    <div class="total-row" style="margin-top:4pt">Total: ₱{{ transaction.total|floatformat:2 }}</div>
    <div class="meta" style="margin-top:4pt">Payment: {{ transaction.get_payment_method_display|default:"—" }}</div>
  </div>

  {% if rental_order %}
  <div class="amber-box">
    🏕️ Return tents by: <strong>{{ rental_order.date_due|date:"N j, Y" }}</strong>
  </div>
  {% endif %}

  {% if print_job %}
  <div class="amber-box">
    🖨️ Print job #{{ print_job.pk }} — Status: {{ print_job.get_status_display }}
  </div>
  {% endif %}
</div>

{# Tear line #}
<div class="tear-line"></div>

{# ===== CUSTOMER COPY ===== #}
<div class="half">
  <div class="receipt-header">
    <div>
      <div class="logo">{{ business_name|upper }}<span>·</span></div>
      <div class="meta" style="margin-top:2pt">Receipt #{{ receipt.receipt_number }}</div>
    </div>
    <div class="meta" style="text-align:right">{{ receipt.issued_at|date:"N j, Y" }}</div>
  </div>

  <div class="customer-row">{{ customer.name }}</div>

  <table>
    <thead>
      <tr><th>Item</th><th class="right">Total</th></tr>
    </thead>
    <tbody>
      {% for item in line_items %}
      <tr><td>{{ item.quantity }}× {{ item.tent_type.name }}</td><td class="right">₱{{ item.line_total|floatformat:2 }}</td></tr>
      {% endfor %}
      {% for item in print_items %}
      <tr><td>{{ item.quantity }}× {{ item.variant.label }}</td><td class="right">₱{{ item.line_total|floatformat:2 }}</td></tr>
      {% endfor %}
    </tbody>
  </table>

  <div class="totals">
    <div class="total-row">Total: ₱{{ transaction.total|floatformat:2 }}</div>
    <div class="meta" style="margin-top:4pt">{{ transaction.get_payment_method_display|default:"—" }}</div>
  </div>

  <div class="thankyou" style="margin-top:20pt">Thank you for choosing {{ business_name }}!</div>
</div>

</body>
</html>
```

- [ ] **Step 6: Run system check**

```powershell
python manage.py check
```

Expected: no errors.

- [ ] **Step 7: Commit**

```powershell
git add core\services.py core\views.py core\urls.py core\templates\core\receipt_pdf.html requirements.txt
git commit -m "feat(receipts): add WeasyPrint PDF view, staff_or_admin_required decorator, receipt template"
```

---

## Task 8: Receipt Email Service + Admin Action + Tests

**Files:**
- Modify: `core/admin.py` — add send receipt action to `ReceiptAdmin`, add `get_readonly_fields` to `TransactionAdmin`
- Modify: `core/tests/test_views.py` — add `ReceiptPDFViewTest` (4 tests)

- [ ] **Step 1: Write the failing tests first**

In `core/tests/test_views.py`, add at the bottom (imports at top of file as needed):

```python
from unittest.mock import patch, MagicMock
from core.models import Receipt


class ReceiptPDFViewTest(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username='admin_receipt', password='pass', role='admin'
        )
        self.staff_user = User.objects.create_user(
            username='staff_receipt', password='pass', role='staff'
        )
        self.customer_user = User.objects.create_user(
            username='cust_receipt', password='pass', role='customer'
        )
        self.customer = Customer.objects.create(name='Test Customer', phone='09170000001')
        self.txn = Transaction.objects.create(
            business=Transaction.Business.PRINTING,
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('0.00'),
            total=Decimal('100.00'),
        )
        self.receipt = Receipt.objects.create(
            transaction=self.txn,
            receipt_number='R-TEST-001',
        )

    def test_redirect_if_not_logged_in(self):
        response = self.client.get(
            reverse('core:receipt_pdf', args=['R-TEST-001'])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response['Location'])

    def test_customer_gets_403(self):
        self.client.login(username='cust_receipt', password='pass')
        response = self.client.get(
            reverse('core:receipt_pdf', args=['R-TEST-001'])
        )
        self.assertEqual(response.status_code, 403)

    @patch('core.views.weasyprint')
    def test_staff_can_view(self, mock_wp):
        mock_html = MagicMock()
        mock_html.write_pdf.return_value = b'%PDF-fake'
        mock_wp.HTML.return_value = mock_html

        self.client.login(username='staff_receipt', password='pass')
        response = self.client.get(
            reverse('core:receipt_pdf', args=['R-TEST-001'])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')

    @patch('core.views.weasyprint')
    def test_download_param_sets_disposition(self, mock_wp):
        mock_html = MagicMock()
        mock_html.write_pdf.return_value = b'%PDF-fake'
        mock_wp.HTML.return_value = mock_html

        self.client.login(username='admin_receipt', password='pass')
        response = self.client.get(
            reverse('core:receipt_pdf', args=['R-TEST-001']) + '?download=1'
        )
        self.assertIn('attachment', response.get('Content-Disposition', ''))
```

- [ ] **Step 2: Run tests — expect 4 failures (view not importing `weasyprint` at module level yet)**

```powershell
python manage.py test core.tests.test_views.ReceiptPDFViewTest -v 2
```

Expected: 4 failures or errors, depending on import structure.

- [ ] **Step 3: Fix `core/views.py` receipt_pdf view to import `weasyprint` at module level** (so the mock path works)

Change the receipt_pdf view body to import weasyprint at the top of `core/views.py` (not inside the function):

At the top of `core/views.py`, add after the Django imports:

```python
try:
    import weasyprint
except ImportError:
    weasyprint = None  # allows tests to run without WeasyPrint installed
```

In the `receipt_pdf` view, remove the `import weasyprint` line from inside the function. Change to use the module-level `weasyprint`:

```python
@staff_or_admin_required
def receipt_pdf(request, receipt_number):
    from .models import Receipt
    from .services import generate_receipt_pdf

    receipt = get_object_or_404(Receipt, receipt_number=receipt_number)
    pdf_bytes = generate_receipt_pdf(receipt)

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    if request.GET.get('download'):
        response['Content-Disposition'] = f'attachment; filename="receipt-{receipt_number}.pdf"'
    else:
        response['Content-Disposition'] = f'inline; filename="receipt-{receipt_number}.pdf"'
    return response
```

Also update `core/services.py` to import `weasyprint` the same way at the top instead of inside `generate_receipt_pdf`:

```python
try:
    import weasyprint
except ImportError:
    weasyprint = None
```

Remove the `import weasyprint` line from inside `generate_receipt_pdf()` and use the module-level name.

The mock path in tests becomes `'core.views.weasyprint'` (patching the module reference in `views.py`). But `generate_receipt_pdf` lives in `services.py`. The view calls `generate_receipt_pdf` which calls `weasyprint`. To keep the mock clean, patch `core.services.weasyprint` in `generate_receipt_pdf`, and in `receipt_pdf` tests patch `core.services.generate_receipt_pdf` directly:

Update the two test methods:

```python
@patch('core.services.generate_receipt_pdf', return_value=b'%PDF-fake')
def test_staff_can_view(self, mock_gen):
    self.client.login(username='staff_receipt', password='pass')
    response = self.client.get(
        reverse('core:receipt_pdf', args=['R-TEST-001'])
    )
    self.assertEqual(response.status_code, 200)
    self.assertEqual(response['Content-Type'], 'application/pdf')

@patch('core.services.generate_receipt_pdf', return_value=b'%PDF-fake')
def test_download_param_sets_disposition(self, mock_gen):
    self.client.login(username='admin_receipt', password='pass')
    response = self.client.get(
        reverse('core:receipt_pdf', args=['R-TEST-001']) + '?download=1'
    )
    self.assertIn('attachment', response.get('Content-Disposition', ''))
```

- [ ] **Step 4: Run receipt tests — expect 4 pass**

```powershell
python manage.py test core.tests.test_views.ReceiptPDFViewTest -v 2
```

Expected: 4 tests pass.

- [ ] **Step 5: Add send receipt admin action to `core/admin.py`**

In `core/admin.py`, update the `ReceiptAdmin` class:

```python
from .services import send_receipt_email

@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ('receipt_number', 'transaction', 'issued_at', 'emailed')
    readonly_fields = ('receipt_number', 'issued_at', 'created_at', 'updated_at')
    list_filter = ('emailed',)
    actions = ['send_receipt_email_action']

    @admin.action(description='Send receipt PDF by email')
    def send_receipt_email_action(self, request, queryset):
        sent = 0
        for receipt in queryset:
            try:
                send_receipt_email(receipt)
                receipt.emailed = True
                receipt.save(update_fields=['emailed'])
                sent += 1
            except Exception as e:
                self.message_user(request, f"Failed to send {receipt.receipt_number}: {e}", level='error')
        if sent:
            self.message_user(request, f"Sent {sent} receipt(s) successfully.")
```

- [ ] **Step 6: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: 235 tests pass (231 + 4 receipt).

- [ ] **Step 7: Commit**

```powershell
git add core\admin.py core\services.py core\views.py core\tests\test_views.py
git commit -m "feat(receipts): add email delivery service, admin action, and receipt PDF view tests"
```

---

## Task 9: Security — Honeypot + Rate Limit Tightening

**Files:**
- Modify: `website/views.py` — time-based honeypot check, tighten inquiry_submit rate limit, add inquiry_reply rate limit
- Modify: `website/templates/website/contact.html` — already has honeypot field from Task 2; verify `form_loaded_at` is present
- Modify: `website/tests/test_views_staff.py` — add `cache.clear()` to `InquiryReplyViewTest.setUp`
- Modify: `website/tests/test_views_public.py` — add `SecurityHardeningTest` (2 new tests)

- [ ] **Step 1: Write the 2 failing tests**

In `website/tests/test_views_public.py`, add:

```python
import time
from django.core.cache import cache


class SecurityHardeningTest(TestCase):
    def setUp(self):
        cache.clear()

    def _make_inquiry_data(self, form_loaded_at=None):
        """Return minimal valid POST data for the contact form."""
        if form_loaded_at is None:
            form_loaded_at = str(int(time.time() * 1000) - 5000)  # 5 seconds ago
        return {
            'name': 'Test User',
            'email': 'test@example.com',
            'phone': '09170000000',
            'subject': 'Test',
            'message': 'Hello from tests',
            'website': '',  # honeypot blank
            'form_loaded_at': form_loaded_at,
        }

    def test_time_honeypot_fast_submit_discards(self):
        """Submissions within 3 seconds are silently discarded."""
        from website.models import Inquiry
        data = self._make_inquiry_data(form_loaded_at=str(int(time.time() * 1000)))
        response = self.client.post(reverse('website:contact'), data)
        # Redirects to thanks (silent discard)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_time_honeypot_slow_submit_passes(self):
        """Submissions after 5 seconds are processed normally."""
        from website.models import Inquiry
        data = self._make_inquiry_data()  # defaults to 5s ago
        response = self.client.post(reverse('website:contact'), data)
        self.assertRedirects(response, reverse('website:contact_thanks'))
        self.assertEqual(Inquiry.objects.count(), 1)
```

- [ ] **Step 2: Run tests — expect 2 failures**

```powershell
python manage.py test website.tests.test_views_public.SecurityHardeningTest -v 2
```

Expected: 2 failures — honeypot check not in view yet.

- [ ] **Step 3: Add time honeypot and rate limit changes to `website/views.py`**

Add `import time` at the top of `website/views.py`.

In the `inquiry_submit` view, add the honeypot check at the very start of the POST handler, before form validation:

```python
# Time-based honeypot: reject submissions under 3 seconds
loaded_at = request.POST.get('form_loaded_at', '')
if loaded_at:
    try:
        elapsed = (time.time() * 1000) - float(loaded_at)
        if elapsed < 3000:
            return redirect('website:contact_thanks')  # silent discard
    except (ValueError, TypeError):
        pass  # malformed value — let normal validation handle it
```

Change the `@ratelimit` decorator on `inquiry_submit` from `rate='5/h'` to `rate='5/d'`:

```python
@ratelimit(key='ip', rate='5/d', method='POST', block=True)
def inquiry_submit(request):
    ...
```

Add a `@ratelimit` decorator to the `inquiry_reply` view:

```python
@ratelimit(key='user_or_ip', rate='3/h', method='POST', block=True)
def inquiry_reply(request, pk):
    ...
```

- [ ] **Step 4: Add `cache.clear()` to `InquiryReplyViewTest.setUp` in `website/tests/test_views_staff.py`**

Find `class InquiryReplyViewTest` and update `setUp`:

```python
def setUp(self):
    from django.core.cache import cache
    cache.clear()
    # ... rest of existing setUp code unchanged
```

- [ ] **Step 5: Run the 2 new security tests — expect pass**

```powershell
python manage.py test website.tests.test_views_public.SecurityHardeningTest -v 2
```

Expected: 2 tests pass.

- [ ] **Step 6: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: 237 tests pass (235 + 2).

- [ ] **Step 7: Commit**

```powershell
git add website\views.py website\tests\
git commit -m "feat(security): time honeypot on contact form, 5/d inquiry rate limit, 3/h reply rate limit"
```

---

## Task 10: Security — Permission Gaps + Error Pages

**Files:**
- Modify: `printing/admin.py` — `ServiceVariantAdmin.get_readonly_fields`
- Modify: `rentals/admin.py` — `TentTypeAdmin.get_readonly_fields`
- Modify: `core/admin.py` — `TransactionAdmin.get_readonly_fields`
- Create: `templates/403.html`
- Create: `templates/404.html`
- Modify: `core/tests/test_views.py` — add `PermissionTighteningTest` (2 tests)

- [ ] **Step 1: Write the 2 failing tests**

In `core/tests/test_views.py`, add:

```python
class PermissionTighteningTest(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='staff_perm', password='pass', role='staff'
        )
        self.admin_user = User.objects.create_user(
            username='admin_perm', password='pass', role='admin'
        )

    def test_staff_cannot_access_sales_report(self):
        self.client.login(username='staff_perm', password='pass')
        response = self.client.get(reverse('core:report_sales'))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_sales_report(self):
        self.client.login(username='admin_perm', password='pass')
        response = self.client.get(reverse('core:report_sales'))
        self.assertEqual(response.status_code, 200)
```

- [ ] **Step 2: Run tests — expect 1 failure** (staff may currently get 200, not 403, on reports)

```powershell
python manage.py test core.tests.test_views.PermissionTighteningTest -v 2
```

Note: if `report_sales` already uses `@admin_required` and returns 403 for staff, both tests pass immediately. Verify by reading `core/views.py` report_sales decorator. If it uses `@login_required` only, update to `@admin_required`.

- [ ] **Step 3: Add `get_readonly_fields` to `printing/admin.py` `ServiceVariantAdmin`**

In `class ServiceVariantAdmin(admin.ModelAdmin)`, add:

```python
def get_readonly_fields(self, request, obj=None):
    ro = list(self.readonly_fields)
    if not request.user.is_superuser:
        ro.append('unit_price')
    return ro
```

- [ ] **Step 4: Add `get_readonly_fields` to `rentals/admin.py` `TentTypeAdmin`**

In `class TentTypeAdmin(admin.ModelAdmin)`, add:

```python
def get_readonly_fields(self, request, obj=None):
    ro = list(self.readonly_fields)
    if not request.user.is_superuser:
        ro += ['default_daily_rate', 'default_deposit']
    return ro
```

- [ ] **Step 5: Add `get_readonly_fields` to `core/admin.py` `TransactionAdmin`**

In `class TransactionAdmin(admin.ModelAdmin)`, add:

```python
def get_readonly_fields(self, request, obj=None):
    ro = list(self.readonly_fields)
    if not (request.user.is_superuser or getattr(request.user, 'role', '') == 'admin'):
        ro.append('status')
    return ro
```

- [ ] **Step 6: Create `templates/403.html`**

```html
{% load static %}
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>403 Forbidden — A5 Services</title>
  <script>const _t=localStorage.getItem('theme')||'light';if(_t==='dark')document.documentElement.classList.add('dark');</script>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{% static 'css/base.css' %}">
  <script src="https://cdn.tailwindcss.com"></script>
  <script>tailwind.config={darkMode:'class',theme:{extend:{fontFamily:{sans:['Plus Jakarta Sans','sans-serif']}}}}</script>
</head>
<body class="min-h-screen bg-slate-50 dark:bg-slate-900 font-sans flex items-center justify-center px-4">
  <div class="text-center max-w-md">
    <div class="text-6xl mb-4">🚫</div>
    <h1 class="text-3xl font-bold text-slate-900 dark:text-white mb-2">Access Denied</h1>
    <p class="text-slate-500 dark:text-slate-400 mb-8">You don't have permission to view this page.</p>
    <a href="javascript:history.back()"
      class="inline-block bg-amber-500 hover:bg-amber-600 text-white font-semibold px-6 py-3 rounded-xl transition-colors">
      Go Back
    </a>
  </div>
</body>
</html>
```

- [ ] **Step 7: Create `templates/404.html`**

```html
{% load static %}
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>404 Not Found — A5 Services</title>
  <script>const _t=localStorage.getItem('theme')||'light';if(_t==='dark')document.documentElement.classList.add('dark');</script>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{% static 'css/base.css' %}">
  <script src="https://cdn.tailwindcss.com"></script>
  <script>tailwind.config={darkMode:'class',theme:{extend:{fontFamily:{sans:['Plus Jakarta Sans','sans-serif']}}}}</script>
</head>
<body class="min-h-screen bg-slate-50 dark:bg-slate-900 font-sans flex items-center justify-center px-4">
  <div class="text-center max-w-md">
    <div class="text-6xl mb-4">🔍</div>
    <h1 class="text-3xl font-bold text-slate-900 dark:text-white mb-2">Page Not Found</h1>
    <p class="text-slate-500 dark:text-slate-400 mb-8">The page you're looking for doesn't exist or has been moved.</p>
    <a href="/"
      class="inline-block bg-amber-500 hover:bg-amber-600 text-white font-semibold px-6 py-3 rounded-xl transition-colors mr-3">
      Go Home
    </a>
  </div>
</body>
</html>
```

- [ ] **Step 8: Run full test suite**

```powershell
python manage.py test -v 1
```

Expected: 239 tests pass (237 + 2).

- [ ] **Step 9: Commit**

```powershell
git add printing\admin.py rentals\admin.py core\admin.py templates\403.html templates\404.html core\tests\test_views.py
git commit -m "feat(security): price/void permission gaps, custom 403/404 pages, session cookie settings"
```

---

## Task 11: Final Phase 6 Verification

- [ ] **Step 1: Full test suite**

```powershell
python manage.py test -v 2
```

Expected: **239 tests pass**, 0 failures, 0 errors.

- [ ] **Step 2: System check**

```powershell
python manage.py check --deploy
```

Expected: HTTPS/HSTS warnings (dev environment — ignore), no new errors beyond Phase 5 baseline.

- [ ] **Step 3: Migrations check**

```powershell
python manage.py showmigrations
python manage.py migrate --check
```

Expected: `--check` exits 0 (no unapplied migrations).

- [ ] **Step 4: Verify static files load**

```powershell
python manage.py collectstatic --noinput
```

Expected: `base.css` and `theme.js` appear in `staticfiles/`.

- [ ] **Step 5: Verify receipt URL resolves**

```powershell
python manage.py shell -c "
from django.urls import reverse
print(reverse('core:receipt_pdf', args=['R-0001']))
"
```

Expected: `/receipts/R-0001/pdf/`

- [ ] **Step 6: Verify dark mode and business settings**

```powershell
python manage.py shell -c "
from django.conf import settings
print(settings.BUSINESS_NAME)
print(settings.STATICFILES_DIRS)
print(settings.SESSION_COOKIE_HTTPONLY)
"
```

Expected:
```
A5 Services
[WindowsPath('D:/System_Project/static')]
True
```

- [ ] **Step 7: Final commit**

```powershell
git add .
git commit -m "chore: Phase 6 complete — A5 Services branded, receipt PDF, security hardened"
```

---

## Self-Review: Spec Coverage Check

| Spec section | Covered? |
|---|---|
| §2 Brand — A5 Services, amber-500 primary, Plus Jakarta Sans + Lora | ✅ Task 1 |
| §3.1 Tailwind CDN + inline config, darkMode: 'class' | ✅ Tasks 1, 2, 4 |
| §3.2 Dark mode toggle, localStorage, sun/moon, no flash | ✅ static/js/theme.js + head script |
| §3.3 static/css/base.css CSS vars, STATICFILES_DIRS | ✅ Task 1 |
| §4.1 Public base — sticky nav, logo, links, hamburger | ✅ Task 2 |
| §4.2 Landing — hero, availability badge, CTA, 3 cards | ✅ Task 2 |
| §4.3 Services — tabs per category, tent card grid | ✅ Task 2 |
| §4.4 Contact — 2-col layout, amber focus, sidebar | ✅ Task 2 |
| §4.5 Contact thanks — amber checkmark card | ✅ Task 2 |
| §4.6 Inquiry mine — status pills; detail — chat bubbles | ✅ Task 3 |
| §5.1 Admin sidebar — w-56, slate-800, amber active link | ✅ Task 4 |
| §5.2 Dashboard — colored stat tiles, amber activity timeline | ✅ Task 5 |
| §5.3 Report pages — consistent header, sticky thead, CSV | ✅ Task 5 |
| §5.4 Inquiry list — tab bar; detail — chat bubbles + pill status | ✅ Task 6 |
| §5.5 Login — centered card, A5 logo | ✅ Task 5 |
| §6.1 WeasyPrint, staff_or_admin_required, ?download=1 | ✅ Task 7 |
| §6.2 Receipt A4 — two halves, tear line, amber box for rentals | ✅ Task 7 |
| §6.3 send_receipt_email(), admin action | ✅ Task 8 |
| §6.4 4 receipt PDF view tests (mock WeasyPrint) | ✅ Task 8 |
| §7.1 inquiry_submit 5/d, inquiry_reply 3/h | ✅ Task 9 |
| §7.2 Time honeypot < 3s → silent discard | ✅ Task 9 |
| §7.3 Price/void permission gaps (ServiceVariant, TentType, Transaction) | ✅ Task 10 |
| §7.3 Custom 403.html and 404.html | ✅ Task 10 |
| §7.4 SESSION_COOKIE_HTTPONLY, CSRF_COOKIE_HTTPONLY, SESSION_COOKIE_AGE | ✅ Task 1 |
| §7.5 2 honeypot tests + 2 permission tests | ✅ Tasks 9, 10 |
| Business settings in config/settings.py | ✅ Task 1 |
| TEMPLATES DIRS for project-level templates | ✅ Task 1 |
| cache.clear() in InquiryReplyViewTest.setUp | ✅ Task 9 |
