# A5 Services — User Guide

> **Audience:** Staff and admin users running the system locally or on a server.
> **Public customers** use the public website only (the contact/inquiry form).

---

## Table of Contents

1. [Running the system locally](#1-running-the-system-locally)
2. [First-time setup](#2-first-time-setup)
3. [User roles explained](#3-user-roles-explained)
4. [Logging in](#4-logging-in)
5. [Staff dashboard](#5-staff-dashboard)
6. [Managing tent rentals](#6-managing-tent-rentals)
7. [Managing printing jobs](#7-managing-printing-jobs)
8. [Handling customer inquiries](#8-handling-customer-inquiries)
9. [Receipts and PDFs](#9-receipts-and-pdfs)
10. [Reports](#10-reports)
11. [Django admin panel](#11-django-admin-panel)
12. [What works locally vs. what needs the internet](#12-what-works-locally-vs-what-needs-the-internet)

---

## 1. Running the system locally

### Prerequisites

Make sure you have done the one-time setup (see §2 below). Then every time you want to use the system:

```powershell
# Open a terminal in the project folder
cd D:\System_Project

# Activate the Python virtual environment
.\venv\Scripts\Activate.ps1

# Start the dev server
python manage.py runserver
```

Open your browser to **http://127.0.0.1:8000/**

- **Public website** (customers see this): http://127.0.0.1:8000/
- **Staff login**: http://127.0.0.1:8000/accounts/login/
- **Staff dashboard**: http://127.0.0.1:8000/dashboard/
- **Django admin panel**: http://127.0.0.1:8000/admin/

Press **Ctrl+C** in the terminal to stop the server.

---

## 2. First-time setup

Run these commands once after cloning or setting up the project.

```powershell
cd D:\System_Project

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Apply all database migrations
python manage.py migrate

# Create your first admin account (you'll be prompted for username + password)
python manage.py createsuperuser

# Optional: load example data (if a fixture exists)
# python manage.py loaddata initial_data.json
```

### Setting up your .env file

Create a `.env` file in the project root (copy `.env.example` if it exists):

```
SECRET_KEY=your-long-random-secret-key-here
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

# Email — for local testing, leave blank to print emails to the terminal
EMAIL_HOST=
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=noreply@a5services.com

# Google OAuth (optional — only needed if customers log in with Google)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
```

**If `EMAIL_HOST` is blank**, Django automatically prints emails to the terminal instead of sending them. This is fine for local testing — you'll see receipt emails and inquiry reminders in your terminal output.

---

## 3. User roles explained

The system has three roles. A user can only have one role.

| Role | What they can do |
|------|-----------------|
| **admin** | Everything — prices, reports, void transactions, manage staff |
| **staff** | Dashboard, create/manage orders and print jobs, handle inquiries. Cannot edit prices or void transactions. |
| **customer** | Log in to view their own inquiries only. Cannot access the dashboard. |

**Creating users:** Use the Django admin panel (`/admin/`) → Users → Add User. Set the `role` field.

---

## 4. Logging in

### Staff / Admin login

Go to **http://127.0.0.1:8000/accounts/login/**

Enter the username and password you created with `createsuperuser` (or that an admin gave you). After login you land on the **dashboard**.

### Customer login (optional)

Customers can log in via the public website using:
- **Google account** (requires internet + configured Google OAuth credentials)
- **Username/password** if a staff member created an account for them

Once logged in, customers see only their own inquiry history at `/inquiries/mine/`.

### Logging out

Click your username in the sidebar at the bottom → **Logout**, or go to `/accounts/logout/`.

---

## 5. Staff dashboard

**URL:** http://127.0.0.1:8000/dashboard/

The dashboard is your home base. At a glance you can see:

| Tile | What it shows |
|------|--------------|
| **Today's Revenue** | Amber — total payments received today |
| **Active Rentals** | Blue — orders currently Out or Reserved |
| **Print Jobs** | Green — active print jobs (Pending + In Progress) |
| **Pending Payments** | Yellow — transactions not yet fully paid |
| **Tents Out** | Orange — total tent units currently rented out |
| **Open Inquiries** | Purple — inquiries still in New or Contacted status |

Below the tiles is a **Recent Activity** feed showing the last 20 log entries across all operations.

**Dark mode:** Click the moon/sun icon in the sidebar to toggle dark mode. The preference is saved in your browser.

---

## 6. Managing tent rentals

### How the rental flow works

1. **Add tent types** in Django Admin (one-time setup)
2. **Create a rental order** in Django Admin or via the admin panel
3. **Record payments** as they come in
4. **Mark as Out** when tents leave, **Returned** when they come back
5. **Issue a receipt** (PDF or printed)

### Setting up tent types (admin one-time)

Go to `/admin/` → **Rentals** → **Tent types** → Add

Fill in:
- **Name**: e.g. "10x10 Canopy Tent"
- **Total units**: how many of this tent you own
- **Default daily rate**: the normal per-day price
- **Default deposit**: the normal deposit amount

### Creating a rental order

Go to `/admin/` → **Rentals** → **Rental orders** → Add

Fill in:
- **Customer**: select existing or the customer's name/phone
- **Date out** / **Date due**: the rental period
- **Status**: start with `Reserved`
- **Line items** (inline table below): choose tent type, quantity, daily rate, deposit

The **Transaction** and **Payment** are recorded separately:

1. After saving the rental order, go to `/admin/` → **Core** → **Transactions** → Add
2. Set Business = `Rental`, link the Customer, fill subtotal/total
3. Add **Payment** records as the customer pays (partial or full)

> **Note:** The business currently manages orders through Django Admin. A POS-style order entry screen is planned for a future phase.

### Rental statuses

| Status | Meaning |
|--------|---------|
| Reserved | Booked but tents not yet out |
| Out | Tents are with the customer |
| Returned | Tents are back, awaiting final payment/closing |
| Closed | Fully settled |
| Overdue | Past due date and not yet returned |

### Checking tent availability

When creating a line item, Django Admin prevents overbooking — it checks the `available_units()` method for the date range. The dashboard "Tents Out" tile shows current utilization.

---

## 7. Managing printing jobs

### How the printing flow works

1. **Set up services and variants** in Django Admin (one-time)
2. **Create a print job** when a customer brings in a job
3. **Attach files** (PDFs, images) to the job
4. **Track status** as the job progresses
5. **Record payment** and issue receipt

### Setting up printing services (admin one-time)

Go to `/admin/` → **Printing** → **Services** → Add

Fill in:
- **Name**: e.g. "Paper Printing"
- **Category**: choose from the dropdown (Paper Printing, Photocopy, ID Printing, etc.)
- **Unit**: Per Page, Per Piece, or Per Sheet
- **Is active**: check this

After saving, go into the service and add **Service Variants** (the inline table):
- **Label**: e.g. "A4 - Color - Single-sided"
- **Size**: A4, A3, Letter, etc.
- **Color mode**: Color or Black & White
- **Sided**: Single-sided or Double-sided
- **Unit price**: price per unit

For **bulk discounts**, go to `/admin/` → **Service variants** → click a variant → add **Pricing Tiers**:
- **Min qty**: e.g. 20
- **Unit price**: e.g. ₱3.50 (cheaper rate for 20+ pages)

The system automatically applies the best matching tier when calculating line totals.

### Creating a print job

Go to `/admin/` → **Printing** → **Print jobs** → Add

Fill in:
- **Transaction**: link to a Transaction (create it first in Core → Transactions)
- **Customer**: the customer placing the job
- **Status**: start with `Pending`
- **Notes**: any special instructions

Add **Print job items** (inline table):
- **Variant**: choose the service variant (e.g. "A4 - Color - Single")
- **Quantity**: number of pages/pieces
- **Unit price**: pre-filled from the variant, but can be overridden at order time (snapshotted)
- **Line total**: auto-calculated when saved (`unit_price × quantity`)

Add **Print files** (inline table):
- Upload the customer's file (PDF, DOCX, image, etc.)
- Fill in **Original name** for display

### Print job statuses

| Status | Meaning |
|--------|---------|
| Pending | Received, not started |
| In Progress | Currently being printed |
| Ready | Done, waiting for pickup |
| Released | Picked up and paid |

---

## 8. Handling customer inquiries

Customers submit inquiries via the public contact form at `/contact/`. Here is the staff workflow:

### Viewing the inquiry list

Go to **http://127.0.0.1:8000/inquiries/**

You'll see tabs:
- **All** — every inquiry
- **New** — just arrived, needs a response
- **Contacted** — you've replied, waiting for customer response
- **Converted** — turned into an actual order
- **Closed** — resolved / not interested

Click any inquiry to open it.

### Replying to an inquiry

Inside an inquiry detail page:
1. Read the conversation thread (customer messages on the right in amber, staff replies on the left in slate)
2. Type your reply in the text box at the bottom
3. Click **Send Reply**

### Changing inquiry status

On the inquiry detail page, use the status buttons at the top:
- **Mark Contacted** — after your first reply
- **Mark Converted** — when the inquiry becomes a real order
- **Close** — when done

### Converting to an order

Click **Convert to Order** (appears when status is Contacted). This opens a note dialog so you can record details, then marks the inquiry as Converted. You then create the actual rental/print order manually in Django Admin.

### Automatic reminder emails

If no staff member has `is_available = True`, the system automatically re-sends reminder emails for inquiries that are still `New`. This runs via a cron/management command:

```powershell
python manage.py send_inquiry_reminders
```

To stop reminders for a specific staff member's shift, mark yourself as **available** in the admin (`/admin/` → Users → your account → check **Is available**).

---

## 9. Receipts and PDFs

### Viewing a receipt

After completing a transaction and payment, a **Receipt** is created. Find it at:

`/admin/` → **Core** → **Receipts**

Or access the PDF directly:
```
http://127.0.0.1:8000/receipts/RCP-001/pdf/
```

Replace `RCP-001` with the actual receipt number.

### Downloading vs. viewing

- **View in browser:** visit the URL above
- **Download as PDF:** add `?download=1` to the URL:
  ```
  http://127.0.0.1:8000/receipts/RCP-001/pdf/?download=1
  ```

### Sending receipts by email

In the Django Admin (`/admin/` → Receipts), select one or more receipts, then choose the action **"Send receipt email to customer"** from the Actions dropdown and click **Go**.

The PDF is generated and emailed to the customer's email address on file. If no email is set for the customer, the action skips them (check the terminal for a warning).

> **Local testing note:** If `EMAIL_HOST` is not configured in your `.env`, Django prints the email content to the terminal instead of sending it. This is safe for testing.

### WeasyPrint note (Windows)

Receipt PDFs require **WeasyPrint** plus **GTK3 libraries**. On Windows, GTK is not installed by default. If you see an error about missing libraries:

1. Download and install GTK3 for Windows from: https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases
2. Restart the terminal and dev server

Until GTK is installed, receipt PDFs will not work but everything else in the system does.

---

## 10. Reports

All reports require **admin** role. Staff cannot access them.

| Report | URL | What it shows |
|--------|-----|---------------|
| Sales | `/reports/sales/` | Revenue by day within a date range |
| Products | `/reports/products/` | Top services/variants by revenue |
| Staff | `/reports/staff/` | Sales performance per staff member |
| Balances | `/reports/balances/` | Outstanding (unpaid/partial) transactions |
| Tents | `/reports/tents/` | Tent utilization and availability |
| Inquiries | `/reports/inquiries/` | Inquiry volume, status breakdown |

### Filtering by date

Most reports show a **date range form** at the top. Fill in From/To dates and click **Apply**.

### Exporting to CSV

Each report has a **Download CSV** link at the top right. Click it to download the current filtered view as a spreadsheet.

---

## 11. Django admin panel

**URL:** http://127.0.0.1:8000/admin/

The admin panel is where you manage master data. Key sections:

### Core

| Section | Use for |
|---------|---------|
| **Users** | Create staff/admin/customer accounts, set roles, toggle availability |
| **Customers** | Customer records with phone, email, notes |
| **Transactions** | Financial records for rentals and print jobs |
| **Payments** | Individual payment entries against a transaction |
| **Receipts** | Issued receipts — view, regenerate, send email |
| **Activity log** | Immutable audit trail of all significant actions |

### Rentals

| Section | Use for |
|---------|---------|
| **Tent types** | Define tent inventory with rates and deposits |
| **Rental orders** | Create and manage rental orders + line items |

### Printing

| Section | Use for |
|---------|---------|
| **Services** | Define service categories (Paper Printing, ID Printing, etc.) |
| **Service variants** | Specific priced options within a service (e.g. A4 Color Single) |
| **Print jobs** | Create and manage print jobs + line items + file uploads |

### Website

| Section | Use for |
|---------|---------|
| **Inquiries** | View all inquiries (simpler view than the staff UI) |
| **Inquiry messages** | Individual messages in each thread |

---

## 12. What works locally vs. what needs the internet

| Feature | Works locally? | Notes |
|---------|---------------|-------|
| Staff dashboard | ✅ Yes | Full functionality |
| Rental orders | ✅ Yes | Via Django Admin |
| Print jobs | ✅ Yes | Via Django Admin |
| Receipts (view/download) | ✅ Yes | Requires WeasyPrint + GTK on Windows |
| Reports + CSV export | ✅ Yes | Admin role only |
| Inquiry management | ✅ Yes | Staff reply/status/convert all work |
| Public contact form | ✅ Yes | Accessible at localhost:8000/contact/ |
| Username/password login | ✅ Yes | Standard Django auth |
| Email sending | ⚠️ Partial | Without SMTP config, emails print to terminal only |
| Google OAuth login | ❌ Needs internet | Requires Google credentials + internet connection |
| Inquiry reminder cron | ✅ Yes | Run `python manage.py send_inquiry_reminders` manually |

### Disabling Google OAuth locally

If you don't have Google credentials, OAuth is simply unused. Standard username/password login at `/accounts/login/` works independently. Leave `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` blank in `.env`.

### Simulating email locally

With no SMTP config, Django uses the **console email backend** (set by default in `DEBUG=True` mode). Every email the system would send appears in your terminal window like this:

```
Content-Type: text/plain; charset="utf-8"
Subject: Your A5 Services Receipt - RCP-001
From: noreply@a5services.com
To: customer@example.com

[email body here]
```

This lets you verify email content without a real mail server.

---

## Quick-reference: Common tasks

| Task | Where |
|------|-------|
| Start the server | `python manage.py runserver` in terminal |
| Create a user | Admin → Users → Add User |
| Add tent inventory | Admin → Tent Types → Add |
| Add printing service | Admin → Services → Add (then add variants) |
| Create a rental order | Admin → Rental Orders → Add |
| Create a print job | Admin → Print Jobs → Add |
| View inquiries | http://127.0.0.1:8000/inquiries/ |
| Download a receipt PDF | http://127.0.0.1:8000/receipts/{number}/pdf/?download=1 |
| Send receipt by email | Admin → Receipts → select → action: Send receipt email |
| View reports | http://127.0.0.1:8000/reports/sales/ (admin only) |
| Run reminder emails | `python manage.py send_inquiry_reminders` |
| Run tests | `python manage.py test` |
