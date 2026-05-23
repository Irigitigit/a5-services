# Phase 6 — Polish & Production Readiness Design Spec

**Project:** A5 Services (formerly "Tent & Print") — Django POS system  
**Date:** 2026-05-23  
**Status:** Approved  
**Baseline:** 231 tests passing, Phases 1–5 complete

---

## 1. Overview

Phase 6 is the final polish phase. It converts a functionally complete but visually minimal app into a production-ready, branded, mobile-friendly system. It covers five tracks, executed in sequence:

1. **Design System Foundation** — shared Tailwind config, fonts, CSS variables, dark mode
2. **Public Website Redesign** — warm & local brand, A5 Services identity
3. **Admin/Staff Interface Redesign** — sidebar nav, clean neutral admin skin
4. **Receipt PDF & Email Delivery** — WeasyPrint A4 receipts with tear-off, email attachment
5. **Security & Permission Hardening** — rate limit tightening, time honeypot, permission gaps, session settings

Design quality gates: `/ui-ux-pro-max` skill for implementation guidance, `/emil-design-eng` for evaluation after each UI task.

---

## 2. Brand Identity

| Property | Value |
|---|---|
| **Brand name** | A5 Services |
| **Tagline** | Tent Rentals & Printing Services |
| **Primary color** | Amber — `#F59E0B` (amber-400), `#D97706` (amber-600 hover) |
| **Neutral scale** | Slate — slate-50 through slate-900 |
| **Heading font** | Lora (serif) — 400, 700 — for public headings and receipts |
| **UI font** | Plus Jakarta Sans — 400, 600, 700 — for all body/UI text |
| **Dark mode** | `darkMode: 'class'` strategy, `localStorage` persistence |
| **Logo mark** | "A5 Services" in Plus Jakarta Sans Bold, amber dot after "5" |

---

## 3. Design System Foundation

### 3.1 Tailwind Configuration

Replace CDN `<script src="https://cdn.tailwindcss.com">` in both base templates with a compiled Tailwind build served from `static/css/main.css`.

**`tailwind.config.js`** (project root):
```js
module.exports = {
  darkMode: 'class',
  content: ['**/templates/**/*.html'],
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
}
```

**`static/css/base.css`** — CSS custom properties for theming:
```css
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
```

**Google Fonts** — loaded via `<link>` in both base templates:
```html
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&family=Lora:wght@400;700&display=swap" rel="stylesheet">
```

### 3.2 Dark Mode Toggle

A `<button id="theme-toggle">` in both base templates (top-right of nav). On click:
- Toggles `dark` class on `<html>` element
- Persists preference to `localStorage('theme')`
- Sun icon shown in dark mode, moon icon in light mode
- On page load: reads `localStorage` and applies class before paint (in `<head>` script tag to prevent flash)

```js
// In <head>, before CSS:
const theme = localStorage.getItem('theme') || 'light';
if (theme === 'dark') document.documentElement.classList.add('dark');
```

### 3.3 Static Files Setup

- `static/css/main.css` — compiled Tailwind output
- `static/css/base.css` — CSS custom properties
- `static/js/theme.js` — dark mode toggle logic
- `config/settings.py` — `STATICFILES_DIRS`, `STATIC_ROOT` already configured

Build command: `npx tailwindcss -i static/css/base.css -o static/css/main.css --minify`

---

## 4. Public Website Redesign

Applies to all templates in `website/templates/website/`.

### 4.1 Base Template (`website/base.html`)

- White nav bar, `max-w-5xl` centered, `h-16`
- Left: "A5 Services" logo (Jakarta Sans Bold, slate-900, amber dot after "5")
- Center links: Services, Contact (slate-600, hover amber-500, active amber underline)
- Right: Sign in with Google / My Inquiries + Sign out (authenticated customer)
- Dark mode toggle button (sun/moon SVG, slate-400 → amber-500 hover)
- Mobile: hamburger menu (`md:hidden`), drawer slides in from right

### 4.2 Landing Page (`landing.html`)

**Hero section:**
- Full-width amber-50 → white gradient background
- H1 in Lora Bold: "Tent Rentals & Printing Services" (slate-900, `text-4xl md:text-5xl`)
- Subtitle in Jakarta Sans: "Quality services for your events, celebrations, and business needs." (slate-600)
- Staff availability badge: animated amber pulse dot + "We're available!" or gray "Leave a message"
- CTA row: solid amber-500 "View Our Services" + outlined slate "Send an Inquiry"

**Services preview (3 cards below hero):**
- Icons: 🏕️ Tent Rental, 🖨️ Printing, ⚡ Fast Turnaround
- Each card: amber icon, bold title, short description, slate-100 background
- Grid: `grid-cols-1 md:grid-cols-3 gap-6`

### 4.3 Services Page (`services.html`)

**Printing services:**
- Tab bar per category (Paper, Photocopy, ID, Lanyard, Shirt, Mug, Sticker)
- Active tab: amber underline border
- Each tab panel: service card with variant table (label / unit price / unit)
- Bulk pricing tiers shown as a "volume discount" badge if any tiers exist

**Tent rental:**
- Visual card grid (not a plain table)
- Each card: tent name (Jakarta Sans Bold), daily rate in amber-600 (`text-2xl`), deposit badge (slate-100 pill)
- `grid-cols-1 md:grid-cols-2 lg:grid-cols-3`

### 4.4 Contact Page (`contact.html`)

- Two-column layout on desktop: `grid-cols-1 md:grid-cols-5`
- Left (3 cols): inquiry form with floating-label style inputs, amber focus rings, amber submit button
- Right (2 cols): warm sidebar — "Why A5 Services?" bullets, static business hours text (hardcoded in template as "Mon–Sat 8am–6pm" — not a DB field)
- Full-width single column on mobile

### 4.5 Contact Thanks (`contact_thanks.html`)

- Centered card, amber checkmark circle icon
- Lora heading: "We've received your inquiry!"
- Subtitle + back-to-home link

### 4.6 Inquiry History — Customer (`inquiry_mine.html`, `inquiry_mine_detail.html`)

- Status badges as colored pills: amber=new, blue=contacted, green=converted, gray=closed
- `inquiry_mine_detail.html`: chat-bubble thread — customer messages right-aligned (amber-50 bg), staff messages left-aligned (slate-100 bg), timestamps in slate-400

---

## 5. Admin/Staff Interface Redesign

Applies to all templates in `core/templates/core/` and `templates/registration/login.html`.

### 5.1 Layout Change: Top Nav → Sidebar

Replace the current `<nav>` top bar with a fixed left sidebar.

**Sidebar structure:**
```
┌─────────────────┐
│  A5 Services •  │  ← Logo (white text, amber dot)
├─────────────────┤
│ Overview        │
│   Dashboard     │
│ Operations      │
│   Inquiries     │
│ Reports         │
│   Sales         │
│   Products      │
│   Staff         │
│   Balances      │
│   Tents         │
│   Inquiries     │
│ System          │
│   Admin Panel   │
├─────────────────┤
│ 👤 username     │
│ 🌙 Dark mode    │
│ Logout          │
└─────────────────┘
```

- Width: `w-56` fixed on desktop, collapses to `w-0` on mobile (hamburger toggle)
- Background: `bg-slate-800 dark:bg-slate-900`
- Text: `text-slate-300`, active: `text-amber-400` + left amber border (`border-l-2 border-amber-400`)
- Section labels: `text-xs uppercase tracking-widest text-slate-500`
- Main content area: `ml-56` on desktop, full width on mobile

### 5.2 Dashboard (`dashboard.html`)

- Stat tiles: `rounded-xl shadow-md` cards with colored icon top-left
  - amber: Today's Sales (₱ value)
  - blue: Rental Sales
  - green: Printing Sales
  - yellow: Pending Jobs
  - orange: Tents Out
  - purple: Open Inquiries (links to inquiry list)
- Recent activity: vertical timeline with action-type icons, slate-700 text

### 5.3 Report Pages (all 6 reports)

Consistent header pattern for every report:
```
[Lora H1: Report Title]    [date_from] → [date_to] [Filter] [Export CSV ↓]
```
- Tables: `divide-y divide-slate-100`, header `bg-slate-50 dark:bg-slate-800`, alternating row tint
- Sticky table headers on scroll: `sticky top-0`
- Number columns: right-aligned, monospace font

### 5.4 Inquiry Management (staff views)

- `inquiry_list.html`: Status filter as tab bar (New / Contacted / Converted / Closed / All) replacing the current dropdown
- `inquiry_detail.html`: Chat-bubble thread (matches customer view), status change as pill button group

### 5.5 Login Page (`registration/login.html`)

- Centered card on `bg-slate-100 dark:bg-slate-900` full-page background
- A5 Services logo above form
- Jakarta Sans labels, amber "Sign In" button, "Sign in with Google" secondary link

---

## 6. Receipt PDF & Email Delivery

### 6.1 WeasyPrint Setup

Add `weasyprint` to `requirements.txt`. New view:
- URL: `GET /receipts/<str:receipt_number>/pdf/`
- Name: `core:receipt_pdf`
- Access: staff OR admin (both can print receipts). Add a `staff_or_admin_required` decorator to `core/views.py` that allows `role in ['staff', 'admin']`, unauthenticated → login redirect, customer → 403.
- Query param: `?download=1` → `Content-Disposition: attachment`, else inline

**Business info in receipts** — Add to `config/settings.py`:
```python
BUSINESS_NAME = "A5 Services"
BUSINESS_ADDRESS = "Your Address Here"
BUSINESS_PHONE = "Your Phone Here"
BUSINESS_EMAIL = "your@email.com"
```
The receipt template reads these via `{{ settings.BUSINESS_ADDRESS }}` using a `settings` context processor, or passed explicitly from the view.

### 6.2 Receipt Template (`core/templates/core/receipt_pdf.html`)

A4 paper, two equal halves separated by a dashed tear line (`border-dashed border-t-2`):

**Top half — Business Copy:**
```
┌────────────────────────────────────────┐
│  A5 SERVICES            Receipt #R-001 │  ← Lora Bold header
│  [Address] [Contact]    Date: May 23   │
│                         Staff: Juan    │
├────────────────────────────────────────┤
│  Customer: Pedro Cruz  |  09171234567  │
├────────────────────────────────────────┤
│  Item                Qty  Price  Total │  ← table
│  ─────────────────────────────────────│
│  4x4 Tent (3 days)    1  ₱500  ₱1500  │
│                            Subtotal:   │
│                            Total: ₱xx  │
│                    Payment: Cash       │
│  ┌──────────────────────────────────┐  │
│  │ 🏕️ Return tents by: May 26, 2026 │  │  ← amber info box (rentals only)
│  └──────────────────────────────────┘  │
└────────────────────────────────────────┘

- - - - - - - CUSTOMER COPY - - - - - - -

┌────────────────────────────────────────┐
│  A5 SERVICES            Receipt #R-001 │
│  [condensed item list]                 │
│  Total: ₱1500  |  Cash                 │
│  "Thank you for choosing A5 Services!" │  ← Lora italic
└────────────────────────────────────────┘
```

**Print job specific additions:**
- Job reference number
- "Status: Ready for pickup" or release status badge

### 6.3 Email Delivery

New function `core/services.py → send_receipt_email(receipt)`:
```python
def send_receipt_email(receipt):
    pdf_bytes = generate_receipt_pdf(receipt)
    email = EmailMessage(
        subject=f"Your receipt from A5 Services — {receipt.receipt_number}",
        body="Please find your receipt attached.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[receipt.transaction.customer.email],
    )
    email.attach(f"receipt-{receipt.receipt_number}.pdf", pdf_bytes, "application/pdf")
    email.send(fail_silently=True)
```

`generate_receipt_pdf(receipt)` → renders `receipt_pdf.html` → passes through WeasyPrint → returns bytes.

**Trigger:** A "Send Receipt" button on the Django admin change page for Receipt objects (custom admin action). Not auto-triggered on save (email is opt-in per transaction).

### 6.4 Tests

`ReceiptPDFViewTest` in `core/tests/test_views.py`:
- `test_redirect_if_not_logged_in`
- `test_customer_gets_403`
- `test_staff_can_view` — mocks WeasyPrint, asserts `content_type == 'application/pdf'`
- `test_download_param_sets_disposition`

WeasyPrint mocked via `unittest.mock.patch('core.views.weasyprint.HTML')` — tests never generate real PDFs.

---

## 7. Security & Permission Hardening

### 7.1 Rate Limit Tightening

| Endpoint | Current | New |
|---|---|---|
| `inquiry_submit` (POST) | `5/h` | `5/d` |
| `inquiry_reply` (POST) | none | `3/h` per user |

### 7.2 Time-Based Honeypot

Add hidden field to contact form:
```html
<input type="hidden" name="form_loaded_at" id="form_loaded_at">
<script>
  document.getElementById('form_loaded_at').value = Date.now();
</script>
```

In `inquiry_submit` view — reject if submit time < 3 seconds after load:
```python
loaded_at = request.POST.get('form_loaded_at', '')
if loaded_at:
    elapsed = (time.time() * 1000) - float(loaded_at)
    if elapsed < 3000:
        return redirect('website:contact_thanks')  # silent discard
```

### 7.3 Permission Gaps Closed

**Price editing (staff cannot edit prices):**
- `ServiceVariantAdmin`: override `get_readonly_fields` — if not `request.user.is_superuser`, add `unit_price` to `readonly_fields`
- `TentTypeAdmin`: same for `default_daily_rate` and `default_deposit`

**Transaction voiding (staff cannot void):**
- `TransactionAdmin`: override `get_readonly_fields` — if not admin role, `status` is readonly

**Custom error pages:**
- `templates/403.html` — "You don't have permission to view this page" + back link, A5 Services styled
- `templates/404.html` — "Page not found" + home link, A5 Services styled
- Register in `config/settings.py`: Django uses these automatically when `DEBUG=False`

### 7.4 Session Security Settings

Add to `config/settings.py`:
```python
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 43200  # 12 hours
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
```

### 7.5 Tests

`SecurityHardeningTest` in `website/tests/test_views_public.py`:
- `test_time_honeypot_fast_submit_discards` — POST with `form_loaded_at` = now (< 3s) → redirects to thanks, no inquiry created
- `test_time_honeypot_slow_submit_passes` — POST with `form_loaded_at` = 5s ago → creates inquiry

`PermissionTighteningTest` in `core/tests/test_views.py`:
- `test_staff_cannot_access_sales_report` — staff GET → 403
- `test_admin_can_access_sales_report` — admin GET → 200

---

## 8. Task Breakdown (for implementation plan)

| Task | Track | Description |
|---|---|---|
| 1 | Design System | Tailwind config, fonts, CSS vars, dark mode toggle, static files build |
| 2 | Public Website | Redesign `website/base.html`, landing, services, contact, thanks pages |
| 3 | Public Website | Redesign inquiry history pages (mine, mine-detail) |
| 4 | Admin Interface | Sidebar layout — `core/base.html` overhaul |
| 5 | Admin Interface | Dashboard tiles, report page headers, login page |
| 6 | Admin Interface | Inquiry list (tab bar) + detail (chat bubbles) |
| 7 | Receipt PDF | WeasyPrint setup, `receipt_pdf.html` template, view + URL |
| 8 | Receipt PDF | Email delivery service, admin action, tests |
| 9 | Security | Time honeypot, rate limit tightening, tests |
| 10 | Security | Permission gaps (price/void), session settings, 403/404 pages |
| 11 | Verification | Full test suite, system check, `/ui-ux-pro-max` + `/emil-design-eng` final review |

---

## 9. Out of Scope (Phase 6)

- Celery / async task queue
- Payment gateway integration
- Customer self-service ordering
- SMS notifications
- i18n / multilingual support
- PostgreSQL migration (production deployment is out of scope for v1)

---

## 10. Design Quality Gates

Every UI task (Tasks 1–6) goes through:
1. **Implementation** using `/ui-ux-pro-max` skill guidance
2. **Evaluation** using `/emil-design-eng` skill before marking complete
3. **Spec compliance review** (standard subagent-driven-development flow)
4. **Code quality review** (standard subagent-driven-development flow)
