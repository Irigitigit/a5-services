# PROJECT_SPEC.md

> Source-of-truth specification for the combined **Tent Rental & Sales** +
> **Printing Shop** management system, with a **public customer website &
> inquiry portal**. Claude Code should read this file in full before producing
> any implementation plan or code.

---

## 1. Overview & Goal

A single web application that serves **two businesses** plus a **public-facing
customer portal**:

1. **Tent business** — renting out tents and selling customized tents.
2. **Printing shop** — paper printing, photocopying, and custom-printed
   products (IDs, lanyards, shirts, mugs, stickers).
3. **Public website & inquiries** — a customer-facing page showing what the
   business offers, with a two-way inquiry system.

The two businesses share staff, customers, payments, receipts, and reporting.
The public site is the only part open to the internet without a login. The
system must run on **desktop and mobile** through a responsive web interface.

### Primary goals
- Replace manual/paper transactions with a digital POS-style system.
- Keep an auditable log of every action.
- Generate and store a digital receipt for every transaction.
- Report total sales across both businesses, separately and combined.
- Let customers see offerings and send inquiries that feed into the system.

### Who uses it
- **Owner/Admin** — full access, sees all reports, manages pricing & inventory.
- **Staff/Cashier** — creates transactions, prints receipts, updates job status,
  responds to inquiries, toggles their availability.
- **Customer (public)** — browses the public site and sends inquiries. May
  inquire as a **guest** (no login) or **sign in via Google/Facebook/etc.** to
  track their inquiries. Customers do **not** place self-service orders in v1.

---

## 2. Tech Stack & Constraints

- **Backend:** Python, Django
- **Database:** SQLite for development; PostgreSQL for production
- **Frontend:** Django templates + a responsive CSS framework (Tailwind based)
  so it works on PC and mobile without a separate mobile app.
- **PDF/receipts:** server-side PDF generation (e.g. WeasyPrint or ReportLab).
- **Auth:**
  - Staff/admin: Django's built-in auth, extended with a role field.
  - Customers: `django-allauth` for social login (Google, Facebook, extensible
    to others). Login is **optional** — guests can also inquire.
- **Email:** an SMTP backend (e.g. Gmail SMTP or a transactional service) — used
  for both receipts and inquiry reminder emails.
- **Background tasks:** a Django **management command run on a schedule via
  cron** for repeating inquiry reminders (simplest for v1). Celery + Redis is an
  option only if real-time/heavier scheduling is needed later — avoid for v1.
- **Spam protection:** honeypot field + optional captcha (e.g. hCaptcha) on the
  public guest inquiry form, plus basic rate limiting.
- Developer is comfortable with Django; prefer **standard Django conventions**
  over clever abstractions.

---

## 3. Architecture — One Project, Four Apps

```
config/            # project settings, urls, wsgi
core/              # shared: users, roles, staff availability, customers,
                   #   transactions, payments, receipts, activity log, dashboard
rentals/           # tent rentals + custom tent sales + tent inventory
printing/          # printing services, pricing, print jobs, file uploads
website/           # PUBLIC: landing pages, services showcase, inquiries + replies
```

### Why this split
- `core` owns everything internal apps share (one customer base, one
  payment/receipt/log system, one dashboard, staff availability).
- `rentals` and `printing` are **independent** internal modules — each can be
  built and tested on its own.
- `website` is the **only public, unauthenticated surface**. Isolating it keeps
  spam/rate-limiting/social-login concerns out of the internal apps.
- **One user base, three roles** (`admin`, `staff`, `customer`). Staff work in
  either business; customers (when they choose to log in) link to a `Customer`
  record. Do not build separate login systems per business.

### Transaction strategy (important)
There is **one base `Transaction`** in `core` that records money, customer,
staff, timestamp, and receipt. Each business links its own order to it:
- A `RentalOrder` / `CustomTentSale` → has a `Transaction`.
- A `PrintJob` → has a `Transaction`.

This keeps sales reporting unified while letting each business keep its own
order details.

---

## 4. Shared / Core Features

- Login, logout, role-based permissions (`admin`, `staff`, `customer`).
- **Staff availability toggle** ("Open" / "Away"). Drives the public site's
  "We're online" vs "Leave a message" indicator, and controls the inquiry
  reminder behaviour (see §7).
- Customer records (name, phone, optional email) — reusable across both
  businesses; receipts can be emailed if an address exists. A customer who logs
  in via social auth is linked to a `Customer` record; guests have no account.
- Unified **Transaction** ledger: every sale, rental, or print job creates one.
- **Payment** records supporting full payment, **partial payment / balance**,
  and (for rentals) **deposits**.
- **Digital receipts**: auto-generated PDF per transaction, stored and
  retrievable, optionally emailed.
- **Activity log**: who did what and when.
- **Dashboard**: today's sales, pending jobs, tents currently out, **open
  inquiries**, recent activity — split by business and combined.
- **Reporting**: sales totals by date range, business, service/product, staff.
  Exportable to CSV.
- Tax handling: a configurable tax rate (can be 0%) applied per transaction.

---

## 5. Tent Business — Features & Workflow

### Features
- **Tent inventory**: tent types, total units owned, units currently available.
- **Rental order**: pick tent(s), rental dates (out/return), quantity, rate.
- **Deposit** taken at rental, refundable on return.
- **Return processing**: mark returned, inspect, apply damage fee or refund
  deposit, free up inventory.
- **Custom tent sales**: a sale (not a rental) for a built-to-order tent —
  specs, agreed price, optional downpayment + balance.
- Rental status: `Reserved -> Out -> Returned -> Closed` (plus `Overdue`).

### Rental workflow
1. Staff selects customer (or creates one) and tent type(s) + quantity.
2. System checks availability for the requested dates.
3. Set rate, period, and deposit -> creates `RentalOrder` + `Transaction`.
4. Take payment (full or partial) + deposit -> receipt generated.
5. On return: mark returned, settle deposit/damage, close order, restock units.

### Custom tent sale workflow
1. Record specs and agreed price -> `CustomTentSale` + `Transaction`.
2. Optional downpayment now, balance later (tracked via `Payment`).
3. On completion/handover: settle balance, generate final receipt.

---

## 6. Printing Shop — Features, Workflow & Pricing

### Services to support
| Service          | Priced by        | Key attributes |
|------------------|------------------|----------------|
| Paper printing   | per page         | size (Folio/A4/A3/Short), color vs B&W, single/double-sided |
| Photocopy/Xerox  | per page         | size, color vs B&W |
| ID printing      | per piece        | single/double-sided |
| Lanyard          | per piece        | — |
| Shirt printing   | per piece        | size/type (optional) |
| Mug printing     | per piece        | — |
| Sticker printing | per piece/sheet  | size (optional) |

### Pricing model (recommended)
Pricing is **data-driven**, not hard-coded, so the owner can change prices
without touching code:
- A `Service` defines the category and its **unit** (`per_page` / `per_piece` /
  `per_sheet`).
- A `ServiceVariant` is one concrete priced item, e.g. *"A4 - Color -
  Single-sided"* with a `unit_price`. Variants carry the relevant attributes
  (size, color_mode, sided) as nullable fields.
- Optional **quantity tiers** (`PricingTier`) give bulk discounts.
- A print order line = `variant x quantity` (with tier applied if any).

### Print job workflow
1. Staff creates a `PrintJob` for a customer.
2. Add one or more line items (variant + quantity); system computes totals.
3. Optional: attach **customer-supplied file(s)** (PDF/image upload).
4. Take payment (full or partial / downpayment).
5. Track job status: `Pending -> In Progress -> Ready -> Released`.
6. On release: settle balance if any, generate receipt.

---

## 7. Public Website & Customer Inquiries

### Public pages (no login required to view)
- **About** — business info and story.
- **Services showcase** — pulls **live** from `printing.Service` /
  `ServiceVariant` and `rentals.TentType` so offerings and prices stay in sync
  automatically (no double-maintenance).
- **Location** — address + embedded map.
- **Contacts** — phone, email, social links (click-to-call, Messenger button).
- Optional **gallery** of past work.
- **Availability indicator** — shows "We're online" when any staff is available,
  else "Leave a message and we'll get back to you."

### Inquiry system
- A customer submits an inquiry choosing what they're interested in
  (`rental` / `printing` / `general`) plus a message.
- **Login is optional:**
  - **Guest**: fills name + phone/email on the form (honeypot + captcha + rate
    limit applied). No account created.
  - **Logged in** (Google/Facebook/etc. via allauth): name/email pre-filled;
    inquiry is linked to their `Customer` record so they can see status/replies.
- **Two-way communication**: each inquiry has a message thread
  (`InquiryMessage`) so staff and customer can reply back and forth.
- Staff can **convert** an inquiry into a `Customer` + order in one step.
- Inquiry status: `new -> contacted -> converted -> closed`.

### Notification behaviour (repeat reminders until staff is active)
- When a new inquiry arrives, staff/owner get an email notification.
- A scheduled **management command (run via cron, e.g. every 15 min)**:
  - Finds inquiries still in status `new` (unhandled).
  - If **no staff is currently available** (no `User.is_available == True`), it
    **re-sends a reminder email** to the owner/staff, respecting a minimum
    interval (tracked via `last_reminder_at`).
  - **Reminders stop** as soon as a staff member becomes available **or** the
    inquiry moves past `new` (i.e. someone handled it).
- This guarantees no inquiry is lost when the shop is unattended, without
  needing real-time websockets.

---

## 8. Data Model

> Listed in dependency order. `core` first, then `rentals`, `printing`,
> `website`. Every model has `created_at` / `updated_at` unless noted.

### core
- **User** (extends `AbstractUser`)
  - `role`: choice (`admin`, `staff`, `customer`)
  - `is_available`: bool (staff presence toggle; default False)
- **Customer**
  - `name`, `phone`, `email` (optional), `notes`
  - `account` -> User (one-to-one, nullable; set for social-login customers)
- **Transaction**
  - `customer` -> Customer (nullable for walk-ins)
  - `staff` -> User
  - `business`: choice (`rental`, `printing`)
  - `subtotal`, `tax_amount`, `total`
  - `status`: choice (`open`, `paid`, `partially_paid`, `void`)
  - `created_at`
- **Payment**
  - `transaction` -> Transaction
  - `amount`, `method` (cash/gcash/etc.)
  - `kind`: choice (`payment`, `deposit`, `downpayment`, `refund`)
  - `paid_at`
- **Receipt**
  - `transaction` -> Transaction (one-to-one)
  - `receipt_number` (unique), `pdf_file`, `issued_at`, `emailed` (bool)
- **ActivityLog**
  - `user` -> User, `action`, `target_type`, `target_id`, `detail`, `timestamp`

### rentals
- **TentType**
  - `name`, `description`, `total_units`, `default_daily_rate`, `default_deposit`
- **RentalOrder**
  - `transaction` -> Transaction (one-to-one)
  - `customer` -> Customer
  - `date_out`, `date_due`, `date_returned` (nullable)
  - `status`: choice (`reserved`, `out`, `returned`, `closed`, `overdue`)
  - `deposit_amount`, `damage_fee` (nullable)
- **RentalLineItem**
  - `order` -> RentalOrder, `tent_type` -> TentType
  - `quantity`, `daily_rate`, `days`, `line_total`
- **CustomTentSale**
  - `transaction` -> Transaction (one-to-one), `customer` -> Customer
  - `specs` (text), `agreed_price`
  - `status`: choice (`in_progress`, `completed`, `handed_over`)

### printing
- **Service**
  - `name`, `category`, `unit` (`per_page`/`per_piece`/`per_sheet`), `is_active`
- **ServiceVariant**
  - `service` -> Service, `label`
  - `size` (nullable), `color_mode` (nullable), `sided` (nullable)
  - `unit_price`, `is_active`
- **PricingTier** (optional)
  - `variant` -> ServiceVariant, `min_qty`, `unit_price`
- **PrintJob**
  - `transaction` -> Transaction (one-to-one), `customer` -> Customer
  - `status`: choice (`pending`, `in_progress`, `ready`, `released`), `notes`
- **PrintJobItem**
  - `job` -> PrintJob, `variant` -> ServiceVariant
  - `quantity`, `unit_price` (snapshot), `line_total`
- **PrintFile**
  - `job` -> PrintJob, `file`, `original_name`, `uploaded_at`

### website
- **Inquiry**
  - `customer` -> Customer (nullable; set if logged in or on conversion)
  - `name`, `phone`, `email` (captured from form or social profile)
  - `service_interested`: choice (`rental`, `printing`, `general`)
  - `status`: choice (`new`, `contacted`, `converted`, `closed`)
  - `handled_by` -> User (nullable), `handled_at` (nullable)
  - `last_reminder_at` (nullable; drives repeat-reminder throttling)
  - `created_at`
- **InquiryMessage** (two-way thread)
  - `inquiry` -> Inquiry
  - `sender`: choice (`customer`, `staff`)
  - `author` -> User (nullable; null for guest customer)
  - `body`, `created_at`

> **Snapshot prices.** Line items store the price *at time of sale*
> (`unit_price` copied onto the line), so later price changes don't rewrite
> historical receipts.
> **Live showcase vs snapshot.** The public website reads current prices live;
> the moment an order is created, prices are snapshotted onto line items.

---

## 9. Reporting

- Total sales by date range — combined and split by business.
- Breakdown by service/product (top printing services / tent types).
- Sales by staff member.
- Outstanding balances (unsettled partial payments).
- Tents currently out / overdue.
- Inquiry funnel: new -> contacted -> converted (conversion rate).
- CSV export for all of the above.

---

## 10. Non-Functional Requirements

- **Responsive**: all primary screens (POS entry, job status, dashboard, public
  site, inquiry thread) usable on a phone. Test at common phone widths.
- **Auditability**: no hard deletes of transactions — use `void` + log.
- **Money**: use `DecimalField`, never floats, for all currency.
- **Permissions**: staff cannot edit prices, void transactions, or view full
  reports unless granted; admin can. Customers can only see their own inquiries.
- **Public surface hardening**: honeypot + captcha + rate limiting on the
  inquiry form; never expose internal IDs or staff data publicly.

---

## 11. Out of Scope for v1 (future ideas)

- Customer self-service **ordering / checkout** (inquiries only for now).
- Online payment gateway integration.
- SMS notifications (email only for v1).
- Real-time in-app push / live chat (websockets).
- Multi-branch support.
- Barcode/QR scanning for tent inventory.

---

## 12. Open Questions (decide before/with the relevant phase)

1. Currency and tax rate? (Set defaults in settings.) Philippines Currency
2. Are walk-in customers allowed without a saved Customer record? If the customer bough a product or services he should a customer record, and if not, he is allowed to leave without a customer record
3. Should deposits be a `Payment` of kind `deposit`, or a field on
   `RentalOrder`? (Spec currently does both — pick one as source of truth.) I'm not sure about this
4. Do printing partial payments / downpayments happen often, or pay-in-full? Sometimes downpayments
5. Receipt numbering format (e.g. `2026-000123`)? Do the example
6. Which social providers at launch? (Google + Facebook, or more?) Google for now
7. Reminder interval and who receives reminder emails (owner only, or all staff)? To all staff
8. Should guest inquiries be moderated/approved, or go straight to staff? I don't know

---

## 13. Suggested Build Order (phased)

- **Phase 1 — Foundation:** project + 4 apps, `User`/roles, staff availability,
  `Customer`, `Transaction`, `Payment`, `Receipt`, `ActivityLog`, admin setup.
  Lock the core data model and get sign-off before moving on.
- **Phase 2 — Tent business:** `TentType` inventory, `RentalOrder` + line items
  + availability check, deposits & returns, `CustomTentSale`.
- **Phase 3 — Printing shop:** `Service` / `ServiceVariant` / pricing,
  `PrintJob` + items, file uploads, job-status tracking.
- **Phase 4 — Dashboard & reporting:** unified dashboard, sales reports, CSV.
- **Phase 5 — Public website & inquiries:** public pages + live services
  showcase, `django-allauth` social login (optional) + guest form with spam
  protection, `Inquiry` + `InquiryMessage` two-way thread, email notification,
  and the cron management command for repeat reminders.
- **Phase 6 — Polish:** receipt PDF styling + email delivery, mobile
  responsiveness pass, permission tightening, captcha/rate-limit hardening.

> Each phase must be independently testable. Stop at the end of each phase for
> review before continuing.
