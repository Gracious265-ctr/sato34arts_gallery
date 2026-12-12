# Sat34Arts Gallery (Django)

Django (MVT) gallery and shop for **Sat34Arts Gallery** (original, one-of-one paintings).
Cash on Delivery and delivery only — no pickup, no online payments. Customers browse and
check out as guests, then track an order by phone or email. The owner runs everything from
the built-in Studio at `/studio/`; Django's admin is not used.

## Stack
- Python / Django 6.x (MVT)
- SQLite by default (dev); PostgreSQL supported via env vars
- Tailwind CDN + custom templates, vanilla JS only

## Project setup (development)

```bash
cd /home/gracious/Documents/djangoprojects/sato43arts_gallery
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # optional; defaults work for local dev
python3 manage.py migrate
python3 manage.py createsuperuser   # first staff/owner account
python3 manage.py runserver
```

Open:
- Public site: `http://127.0.0.1:8000/`
- Studio (staff only): `http://127.0.0.1:8000/studio/login/`

## Environment variables
See `.env.example`.

- `DEBUG=1` for development, `DEBUG=0` for production
- `SECRET_KEY` must be set in production
- `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` must be set in production
- Database:
  - SQLite default (no DB env needed)
  - PostgreSQL: set `DB_ENGINE=postgres` or `POSTGRES_DB` plus credentials
- `TRUSTED_PROXY_COUNT` (default `0`): number of trusted reverse proxies. `X-Forwarded-For`
  is only honoured when this is greater than zero. Keep it `0` unless you run a proxy you control.
- `STAFF_SESSION_IDLE_TIMEOUT` (default `7200` seconds): staff sessions expire after this
  much inactivity.
- `CACHE_BACKEND` / `CACHE_LOCATION`: cache used for login throttling and rate limits.

## Features
- Gallery browsing, artwork detail, search/filter/sort; only published + available paintings are public
- Session cart, guest checkout (COD, delivery address, MWK prices)
- Atomic checkout reservation with DB locking, reservation expiry sweep
- Public order tracking by phone or email, plus tokenized confirmation page
- Studio staff area: dashboard, paintings, categories, orders, deliveries, COD ledger,
  reports with CSV export, gallery settings, audit log, staff accounts
- COD confirmation with exact amount; delivery status transitions with history
- Audit logging for every staff mutation and authentication event

## Staff access
- `/studio/login/` is the only sign-in page. Anonymous visitors and customers never see a link to it.
- Every other `/studio/` URL returns 404 unless the user is an active staff/administrator.
- Staff management is superuser-only; customers are deactivated with
  `python3 manage.py deactivate_customer_accounts` (add `--dry-run` to preview).

## Throttling and caching
Failed staff logins are limited to 5 per email and 20 per IP per 15 minutes. The counters live
in Django's cache. The default `LocMemCache` is **per-process**, so in production you must
configure a shared cache (Redis, or Django's database cache) or the limits can be bypassed by
hitting another worker. See `CACHES` in `sato43arts_gallery/settings.py`.

## Deployment checklist
- [ ] Set `DEBUG=0` in `.env`
- [ ] Set a strong `SECRET_KEY` in `.env`
- [ ] Set `ALLOWED_HOSTS` to your production domain(s)
- [ ] Set `CSRF_TRUSTED_ORIGINS` to your production frontend URLs
- [ ] Set `DB_ENGINE=postgres` and all `POSTGRES_*` vars (or keep SQLite for dev)
- [ ] Configure a shared cache (`CACHE_BACKEND`/`CACHE_LOCATION`) for throttling
- [ ] Set `TRUSTED_PROXY_COUNT` if you run a reverse proxy
- [ ] Run `python3 manage.py migrate` on the production database
- [ ] Run `python3 manage.py collectstatic`
- [ ] Configure your web server (Nginx/Apache) to serve static files and media
- [ ] Enable HTTPS (SSL certificate) and configure `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`
- [ ] If behind a proxy, set `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')`
- [ ] Create the owner account: `python3 manage.py createsuperuser`
- [ ] Run the test suite: `python3 manage.py test`

## Tests

```bash
python3 manage.py test
```

## Operations notes
- Reservation expiry sweep (safe/idempotent): `python3 manage.py release_expired_reservations`
- Configure reservation window with `ORDER_RESERVATION_MINUTES` (default 60).
- Local PostgreSQL test DB creation may fail on systems with collation mismatch; use a
  pre-created test DB (`DATABASES['default']['TEST']['NAME']`) and `--keepdb` when needed.
- Password recovery for staff: `python3 manage.py changepassword <email>` on the server.

## Smoke test checklist
- [ ] Home/gallery loads (`/`)
- [ ] Artwork detail loads and shows Add to Cart
- [ ] Add to cart / remove from cart works
- [ ] Guest checkout (COD) creates order, payment (pending), delivery (pending), and reserves artwork
- [ ] Guest can track an order by phone or email
- [ ] `/studio/login/` signs in staff; `/studio/` dashboard loads
- [ ] Studio: add a painting, publish it, confirm a COD payment, update a delivery
- [ ] Studio: reports and CSV export work
- [ ] `/admin/` returns 404 (Django admin is intentionally not installed)
