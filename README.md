# TopClosetVault

A simple, dynamic Django website for pre-owned luxury fashion. You can edit the site content from Django admin, and open pages update live without refreshing.

## What Is Included

- **Editable content**: website name, logo, contact details, social links, home banners, "How it works" steps, trust points, and FAQs.
- **Shop catalog**: categories, brands, products, and multiple photos per product.
- **Simple product status**: Draft (hidden from visitors), Available, Reserved, and Sold.
- **Easy website pages**: Home, Shop (search, filters, sorting, page numbers), Product Details (gallery + similar items), and Contact.
- **Admin dashboard**: photo previews, bulk status actions, product counts by status, and unread message count.
- **Live updates**: Django Channels, Daphne, and WebSockets refresh open visitor pages and alert staff when a new contact message arrives.
- **Form safety**: browser and server checks, price above 0, valid email and Indian mobile number, photo check (JPG/PNG/WEBP, max 5 MB), spam trap, and repeat-submit guard.

> Note: Cart, payment, consignment, authenticity check, valuation, and shipping are **not** built yet.

## Easy Setup Steps (Windows PowerShell)

```powershell
# 1. Go to the project folder
cd C:\Users\Rahul\.gemini\antigravity\scratch\TopClosetVault

# 2. Turn on the virtual environment
.\venv\Scripts\Activate.ps1

# 3. Install packages
pip install -r requirements.txt

# 4. Copy the example settings file (only needed the first time)
Copy-Item .env.example .env
# Generate a secret key and put it in .env with DEBUG=True and ALLOWED_HOSTS=localhost,127.0.0.1
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# 5. Update the database
python manage.py migrate

# 6. Load sample data (clearly marked as [Sample])
python manage.py seed_sample_data

# 7. Create your admin login (no password is saved in code)
python manage.py createsuperuser

# 8. Start the server with live updates (Daphne / ASGI)
python manage.py runserver
# Or run Daphne directly:
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

## How to Test Live Updates

1. Open `http://127.0.0.1:8000/` in one browser window.
2. Open `http://127.0.0.1:8000/admin/` in a second window and sign in.
3. Change a home banner, FAQ, or product status (for example, move a product from Available to Reserved).
4. Watch the first window update automatically without refreshing.

## Run Tests

```powershell
python manage.py check
python manage.py test
```

## User Accounts

- **Sign Up & Log In**: Users sign up with name, email, optional 10-digit Indian mobile number, and password. Login uses email and password with repeat-attempt protection.
- **Passwords**: Change password while logged in, or use Forgot Password (reset emails print in the terminal during local development).
- **Profile & Addresses**: Edit profile details, add/edit/delete addresses with 6-digit Indian PIN code checks, and choose one default address.
- **Wishlist**: Save and remove products. When an admin changes a product to Reserved or Sold, open wishlist pages update live without refreshing.
- **Admin**: Manage users (with Block / Unblock actions), addresses, and wishlists from `/admin/`.

## Shopping Cart & Orders (Cash on Delivery)

- **Cart**: Add or remove Available products (always quantity 1), move items to wishlist, and keep guest cart items after logging in.
- **Checkout & Orders**: Requires login, uses saved or new delivery address, calculates totals on the server, prevents double-click duplicates, and marks items `Reserved` atomically so two users cannot buy the same item.
- **Order Rules**: Valid transitions only (`Placed → Confirmed → Shipped → Delivered`). Delivered marks items `Sold`. Users can cancel before `Shipped`, making items `Available` again.
- **Live Updates**: Private `/ws/my-orders/` updates only a user's own orders; staff receive live alerts when new orders arrive.

## Razorpay Test Mode Setup

This project **only** accepts Razorpay test keys starting with `rzp_test_`. Never commit your secrets to GitHub.

1. Sign in to the [Razorpay Dashboard](https://dashboard.razorpay.com/) and switch to **Test Mode**.
2. Go to **Settings → API Keys** and generate a test Key ID (`rzp_test_...`) and Key Secret.
3. Add them to your local `.env` file:

```env
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_key_secret
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret
```

4. For local webhook testing, expose port `8000` using a public tunnel (such as `ngrok http 8000` or Cloudflare Tunnel), then add this webhook URL in **Settings → Webhooks**:
   - URL: `https://<your-tunnel-domain>/orders/webhooks/razorpay/`
   - Events: `payment.captured`, `order.paid`, `payment.failed`
   - Set the same secret in `RAZORPAY_WEBHOOK_SECRET`.
5. On checkout, choose **Pay Online (Razorpay — Test Mode)** and use Razorpay's current official test card or test UPI details from the Razorpay docs.
6. Release expired unpaid 15-minute reservations anytime with:

```powershell
python manage.py release_expired_reservations
```

## Consignment (Sell With Us)

- **Seller Flow**: Logged-in users submit items with 3–8 photos (JPG/PNG/WEBP, max 5 MB) and an optional private purchase bill. Items can be saved as Draft and submitted later.
- **Process**: `Draft → Submitted → Under Review → Authenticity Check → Price Offered → Accepted → Listed → Sold` (plus `Needs More Details`, `Rejected`, and `Withdrawn`).
- **Manual Checks**: Staff record manual authenticity checks (`Pass`, `Fail`, `Need More Details`) and valuation offers (price, commission %, expiry date). Failed items cannot be listed.
- **Earnings & Privacy**: Delivering an order marks the consignment `Sold` and records seller earnings (staff mark earnings `Paid` manually). Purchase bills are private (owner and staff only).
- **Live Updates**: Sellers get live status updates via `/ws/my-consignments/`; staff get notified about new submissions.

## Shipping

- **Public Info & PIN Checker**: `/shipping/` shows current standard shipping charge, free shipping threshold, and a 6-digit PIN code delivery checker.
- **Server-Side Charges**: Shipping charges are calculated on the server at checkout and included in Razorpay `amount_paise`. Old orders keep their saved charge.
- **Order Tracking**: Buyers see a live tracking timeline on the order detail page. Only `Paid` online orders or `Cash on Delivery` orders can be shipped.
- **Seller Item Shipping**: Sellers can add inbound courier details; staff mark items `Received` before authenticity checks and track returns for rejected or withdrawn items.
- **Safe Links**: Tracking links must start with `http://` or `https://`.

## Guides & Reports

- [User Guide](docs/USER_GUIDE.md)
- [Database Diagram](docs/DATABASE_DIAGRAM.md)
- [Test & Audit Report](docs/TEST_REPORT.md)

## Production Environment Variables

When `DEBUG=False`, HTTPS security flags turn on automatically and can be overridden in `.env` if needed:

- `SECURE_SSL_REDIRECT` (default `True`)
- `SESSION_COOKIE_SECURE` (default `True`)
- `CSRF_COOKIE_SECURE` (default `True`)
- `SECURE_HSTS_SECONDS` (default `31536000`)
- `SECURE_HSTS_INCLUDE_SUBDOMAINS` (default `True`)
- `SECURE_HSTS_PRELOAD` (default `True`)

## Live Support Chat & Admin Dashboard

- **Support Chat**: Logged-in users can start chats at `/chat/`, exchange live messages over `/ws/chat/<id>/`, and see saved history after refresh. Staff reply directly from `/admin/core/chatconversation/`.
- **Admin Dashboard**: Visit `/admin/` to see live cards (Users, Products, Orders, Paid non-refunded Revenue, Unread messages) and 5 Chart.js graphs with date filters (`7`, `30`, `90`, `365` days).
- **Info & Sample Policy Pages**: `/about/`, `/faq/`, `/privacy/`, `/terms/`, and `/returns/` (policy pages are clearly labeled as sample text).

## Separate Staff Panel (`/panel/`)

- **Staff Login**: `http://127.0.0.1:8000/panel/login/` (email + password, active staff only, no sign-up).
- **Dashboard**: `http://127.0.0.1:8000/panel/` with sidebar, top bar, mobile menu, 6 stat cards, 5 live Chart.js graphs, recent orders, and recent messages.
- **Technical Admin**: `http://127.0.0.1:8000/admin/` remains available for superuser use.
