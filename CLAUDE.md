# CLAUDE.md

Standing rules for working on this project. Read this on every session start.
The full feature spec, data model, and build order live in **`PROJECT_SPEC.md`** —
that file is the source of truth. Re-read it whenever context is unclear; this
file is just *how we work*, not *what we build*.

---

## What this project is

A single Django web app for two businesses + a public portal:
- **Tent rental & sales** (POS-style)
- **Printing shop** (paper, photocopy, IDs, lanyards, shirts, mugs, stickers)
- **Public website & customer inquiries** (the only public, unauthenticated part)

Runs on desktop and mobile via responsive web (no separate mobile app).

---

## Stack

- Python, Django
- SQLite (dev) / PostgreSQL (prod)
- Django templates + Tailwind-based CSS (responsive)
- `django-allauth` for optional customer social login (Google/Facebook)
- WeasyPrint or ReportLab for receipt PDFs
- Email via SMTP (receipts + inquiry reminders)
- Repeat inquiry reminders: a management command run by **cron** (no Celery in v1)

---

## Architecture — one project, four apps

```
config/    project settings, urls, wsgi
core/      users, roles, staff availability, customers, transactions,
           payments, receipts, activity log, dashboard
rentals/   tent rentals, custom tent sales, tent inventory
printing/  services, pricing, print jobs, file uploads
website/   public pages, services showcase, inquiries + reply threads
```

Ownership rules:
- Shared concepts (User, Customer, Transaction, Payment, Receipt, ActivityLog)
  live in `core`. Do **not** duplicate them in other apps.
- `rentals` and `printing` are independent and must not import from each other.
- `website` is the only public surface; keep spam/login/rate-limit logic here.
- One user base, three roles: `admin`, `staff`, `customer`. No per-business login.

---

## How we work (workflow rules)

1. **Plan before code.** When asked for something new, propose a short plan
   first and wait for approval. Do not start writing code unprompted.
2. **Build one phase at a time** following the phased build order in
   `PROJECT_SPEC.md` (Phase 1 -> 6). **Stop at the end of each phase** so I can
   test before continuing.
3. **Lock the data model in Phase 1** and get my sign-off before building
   features on top of it — most later bugs trace back to model mistakes.
4. **Surface decisions, don't guess.** If something is ambiguous or hits an
   "Open Question" from the spec, ask me instead of assuming.
5. Keep changes scoped to the current task. Don't refactor unrelated code or
   add features that weren't requested.

---

## Coding conventions (hard rules)

- Prefer **standard Django conventions** over clever abstractions. I'm
  comfortable with Django but value readable, conventional code.
- **Money is always `DecimalField`** — never floats, anywhere.
- **No hard deletes of transactions.** Use a `void` status + an `ActivityLog`
  entry instead.
- **Snapshot prices** onto order/job line items at time of sale, so later price
  changes never rewrite historical receipts. The public showcase reads live
  prices; orders freeze them.
- Use `ModelForm`s for input; keep business logic in models/managers or small
  service functions, not in templates or fat views.
- Write **explicit migrations**; show me migration changes, and don't apply them
  silently without telling me.
- Every model gets `created_at` / `updated_at` unless noted otherwise.
- Add docstrings/comments only where intent isn't obvious. Don't over-comment.
- Briefly explain any non-obvious design choice when you make it.

---

## Permissions & safety

- Staff cannot edit prices, void transactions, or view full reports unless
  granted; admin can.
- Customers can only ever see their own inquiries.
- Public inquiry form needs honeypot + captcha + rate limiting before launch.
- Never expose internal IDs or staff data on the public site.

---

## Common commands

```bash
# run dev server
python manage.py runserver

# migrations
python manage.py makemigrations
python manage.py migrate

# create an admin user
python manage.py createsuperuser

# run tests
python manage.py test

# send/repeat inquiry reminder emails (run via cron in prod, e.g. */15 min)
python manage.py send_inquiry_reminders
```

---

## Reminder behaviour (so the cron command is built right)

`send_inquiry_reminders` should: find inquiries still in status `new`; if **no**
staff has `is_available = True`, re-send a reminder email respecting a minimum
interval tracked by `Inquiry.last_reminder_at`; **stop** reminding once any staff
becomes available or the inquiry leaves `new`. One immediate email is sent when a
new inquiry first arrives.

---

## Don'ts

- Don't make `rentals` and `printing` depend on each other.
- Don't introduce Celery, websockets, SMS, or a payment gateway in v1 — they're
  explicitly out of scope (see `PROJECT_SPEC.md` §11).
- Don't build customer self-service ordering — inquiries only for now.
- Don't skip ahead to a later phase without finishing and getting sign-off on
  the current one.
