# TopClosetVault

A Django platform for buying and consigning pre-owned luxury fashion, with structured authenticity checks, valuation guidance, and careful insured shipping.

## Week 1 Scope

- Django 5.2 LTS project (`config`) with modular apps: `core`, `accounts`, `catalog`, `cart`, `orders`, `consignments`, `authenticity`, `valuation`, `shipping`
- Environment-driven settings via `python-dotenv` (`SECRET_KEY` required, `DEBUG` defaults to `False`, `TIME_ZONE = "Asia/Kolkata"`)
- Custom `accounts.User` model extending `AbstractUser` with case-insensitive unique email and optional validated Indian mobile number
- Reusable validators in `core/validators.py` for image uploads (JPG, PNG, WEBP, max 5 MB, verified real image) and Indian phone numbers
- Minimal luxury responsive UI built with Django templates, Bootstrap 5, custom CSS, and vanilla JavaScript
- Coming soon pages for unbuilt routes, plus custom `404` and `500` error pages
- Unit tests covering setup, routes, custom user uniqueness, validators, admin login, and static asset discovery

## Windows Setup

```powershell
# 1. Create and activate the virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install pinned dependencies
pip install -r requirements.txt

# 3. Create your local .env from the template
Copy-Item .env.example .env
# Generate a strong SECRET_KEY and set DEBUG=True for local development:
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# 4. Run checks and migrations
python manage.py check
python manage.py migrate

# 5. Create an admin superuser (you will be prompted for email and password)
python manage.py createsuperuser

# 6. Run the test suite
python manage.py test

# 7. Start the development server
python manage.py runserver
```

## Notes

- Never commit `.env`, `db.sqlite3`, or user-uploaded files in `media/products/` and `media/uploads/`.
- Media files are served by Django only when `DEBUG=True`.
