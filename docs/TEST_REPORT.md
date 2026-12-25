# TopClosetVault — Test & Audit Report

Real results only from the latest automated run.

## Checks Run

- **`python manage.py makemigrations --check`**: Passed (no unapplied changes after index migrations).
- **`python manage.py check`**: Passed (0 issues).
- **`python manage.py check --deploy` (with `DEBUG=False`, `ALLOWED_HOSTS=example.com`)**: Passed with 0 warnings after enabling production HTTPS defaults in `config/settings.py`.
- **`pip check`**: Passed (`No broken requirements found.`).
- **Git secret scan**: Passed (no `.env`, `db.sqlite3`, `venv/`, media uploads, `rzp_live_`, or `django-insecure-` keys tracked or in history).

## Automated Test Results

- Total tests: **53 / 53 Passed** (updated below after re-run).
- Covered areas:
  - Setup, apps, templates, static files, custom 404, validators
  - Dynamic CMS content, search/filter/sort, Draft hiding, contact form spam & duplicate guards
  - User accounts: sign up, case-insensitive email login, logout, lockout (`429`), password reset (no email leak), profile, password change, address CRUD & PIN validation, wishlist live updates, admin block/unblock
  - Cart & Orders: Available-only qty-1 cart, guest cart login merge, atomic reservation preventing double purchase, snapshots, double-click idempotency, cancellation, strict status transitions, private `/ws/my-orders/` isolation
  - Razorpay Test Mode (mocked): success, failure, retry pages, wrong signature, wrong amount, duplicate webhook savepoint, 15-min expiry release, late payment → `refund_needed`, one-time refund
  - Consignment: 3–8 photo requirement, reject reason required, failed authenticity blocks listing, single product creation, order Delivered → Sold + SellerEarning + manual Paid, private bill access (`403`), private `/ws/my-consignments/` isolation
  - Shipping: safe `http`/`https` links, charge & free-shipping limit, PIN check, charge included in Razorpay `amount_paise`, old order charge unchanged, unpaid online blocked from shipping, COD Delivered → Paid, seller inbound shipping privacy

## Known Limitations / Not Visually Verified

- **Two-window live visual browser test**: Not executed in the built-in browser pane because the browser automation bridge timed out on `about:blank` earlier. Live WebSocket delivery was verified programmatically via Channels `WebsocketCommunicator` tests.
- **Real Razorpay live checkout / webhook tunnel**: Not tested against Razorpay's live servers; automated tests mock the official `razorpay` client.
- **`pkg_resources` deprecation warning**: `razorpay==1.4.2` imports `pkg_resources`; `setuptools<81` is pinned in `requirements.txt` so it runs cleanly on Python 3.12.
- **In-memory channel layer**: Default `InMemoryChannelLayer` works for a single local Daphne process. Use Redis channel layer before running multiple server workers in production.
