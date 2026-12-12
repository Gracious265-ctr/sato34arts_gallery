# Sat34Arts Studio — Owner's Guide

The Studio is the private back office at `/studio/`. There is no Django admin in this
project; `/admin/` returns 404.

## First-time setup

Create the owner account from the server:

```bash
python3 manage.py createsuperuser
```

You are asked for an **email address** (this is the login name), a username, and a password.
After that, sign in at `/studio/login/`.

## Password recovery

There is no email-based reset. On the server run:

```bash
python3 manage.py changepassword owner@example.com
```

You can also change your own password inside the Studio under **Change password**.

## Daily workflow

### 1. Add a painting
1. **Paintings → Add painting**.
2. Fill in title, description, category, price (MWK), medium, dimensions and year.
3. Upload a primary photo and any extra images. Only one extra image can be marked primary.
4. Save. The reference code (SAT-0001) is generated automatically.
5. Use **Publish** when it is ready. Draft and archived paintings are hidden from the public gallery.

Reserved or sold paintings cannot be unpublished or have their price changed. Sold is only
set by COD confirmation, never by hand. A painting with order history can be archived but not
deleted.

### 2. Confirm a COD payment
1. **Orders → open the order**.
2. Check the delivery address and items.
3. When the cash is in hand, enter the **exact amount** in the Payment panel and confirm.
   The payment becomes paid, the delivery becomes delivered, the order becomes delivered and
   the painting becomes sold/archived.

### 3. Update a delivery
Use **Deliveries** for the queue, or the Delivery panel on an order. Only valid transitions are
offered (for example pending → processing → shipped → delivered). Add a note if useful; it is
kept in the timeline.

### 4. Cancel an order
On the order page, add a reason and confirm. Only unpaid, unshipped orders can be cancelled.
The painting reservation is released.

### 5. Run a report
**Reports** → choose a date range and optional payment status → apply. Totals reconcile with
the **Payments** ledger. Use **Export CSV** for a spreadsheet copy (formula-like cells are
neutralised).

### 6. Change gallery settings
**Gallery settings** controls the public tagline, about text, contact details, social links,
policies, logo and the default delivery charge used at checkout.

## Staff accounts (superusers only)

**Staff accounts** lets a superuser add staff, deactivate/reactivate them and set a new
password. Accounts are never deleted. You cannot deactivate yourself or the last active
superuser.

## Notes for the site administrator
- Failed logins are throttled (5 per email / 20 per IP per 15 minutes). In production a shared
  cache such as Redis or the database cache must be configured, otherwise each worker has its
  own counters.
- `TRUSTED_PROXY_COUNT` controls whether `X-Forwarded-For` is honoured for client IPs.
- Old customer accounts can be disabled in bulk:
  `python3 manage.py deactivate_customer_accounts --dry-run` then without `--dry-run`.
