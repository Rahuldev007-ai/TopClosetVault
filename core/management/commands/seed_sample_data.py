"""Seed clearly marked sample data for TopClosetVault.

Safe to run multiple times (idempotent). Does not overwrite existing admin edits.
"""
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from catalog.models import Brand, Category, Product, ProductImage
from core.models import FAQ, HomeBanner, HowItWorksStep, SiteSettings, TrustPoint


def _attach_static_image(model_instance, field_name: str, static_rel_path: str, dest_name: str):
    """Attach a copy of a static image to an ImageField if the file exists."""
    src = Path(settings.BASE_DIR) / "static" / static_rel_path
    if not src.exists():
        return
    field = getattr(model_instance, field_name)
    if field and field.name:
        return
    with src.open("rb") as f:
        field.save(dest_name, File(f), save=True)


class Command(BaseCommand):
    help = "Load clearly marked sample data for testing the dynamic TopClosetVault site."

    def handle(self, *args, **options):
        # 1. Site settings
        site, created = SiteSettings.objects.get_or_create(
            pk=1,
            defaults={
                "site_name": "TopClosetVault",
                "tagline": "Pre-owned luxury fashion, checked with care.",
                "contact_email": "hello@example.com",
                "contact_phone": "+919876543210",
                "contact_address": "Sample Address, Mumbai, India",
                "instagram_url": "https://instagram.com",
                "footer_note": "Sample content for testing. Change it anytime in Admin.",
            },
        )
        if created:
            self.stdout.write("Created default SiteSettings.")

        # 2. Home banner
        if not HomeBanner.objects.exists():
            banner = HomeBanner.objects.create(
                label="Pre-Owned Luxury (Sample)",
                title="Good fashion deserves a second home.",
                subtitle="Browse checked bags, watches, clothes, and shoes. Everything on this page can be edited in Django admin.",
                primary_button_text="View Products",
                primary_button_url="/catalog/",
                secondary_button_text="Contact Us",
                secondary_button_url="/contact/",
                sort_order=1,
                is_active=True,
            )
            _attach_static_image(banner, "image", "images/hero-luxury.jpg", "sample-hero-luxury.jpg")
            self.stdout.write("Created sample home banner.")

        # 3. How it works steps
        if not HowItWorksStep.objects.exists():
            steps = [
                (1, "Pick an Item", "Search or filter our shop to find the piece you like."),
                (2, "Check the Details", "Read the clear condition notes and view every photo."),
                (3, "Send a Message", "Use the Contact page to ask questions or check availability."),
            ]
            for num, title, desc in steps:
                HowItWorksStep.objects.create(step_number=num, title=title, description=desc, is_active=True)
            self.stdout.write("Created sample 'How it works' steps.")

        # 4. Trust points
        if not TrustPoint.objects.exists():
            points = [
                (1, "Careful Checks", "Every listed item is reviewed before it goes live."),
                (2, "Honest Condition Notes", "We describe marks, wear, and missing items plainly."),
                (3, "Live Updates", "Changes made in admin appear right away on open pages."),
            ]
            for order, title, desc in points:
                TrustPoint.objects.create(sort_order=order, title=title, description=desc, is_active=True)
            self.stdout.write("Created sample trust points.")

        # 5. FAQs
        if not FAQ.objects.exists():
            faqs = [
                (1, "Are these products real items for sale?", "No. Items marked [Sample] are demo items for testing this website."),
                (2, "Why do some items say Reserved or Sold?", "Status updates automatically when the admin changes an item."),
                (3, "How can I ask about a product?", "Click Contact Us in the menu and send a short message."),
            ]
            for order, q, a in faqs:
                FAQ.objects.create(sort_order=order, question=q, answer=a, is_active=True)
            self.stdout.write("Created sample FAQs.")

        # 6. Categories
        category_specs = [
            ("Handbags", "handbags", "Classic shapes and everyday bags", "images/category-handbags.jpg", 1),
            ("Watches", "watches", "Simple, lasting timepieces", "images/category-watches.jpg", 2),
            ("Clothes", "clothes", "Coats, knitwear, and staples", "images/category-apparel.jpg", 3),
            ("Shoes", "shoes", "Heels and leather essentials", "images/category-footwear.jpg", 4),
        ]
        categories = {}
        for name, slug, desc, img_path, order in category_specs:
            cat, cat_created = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": desc,
                    "sort_order": order,
                    "is_active": True,
                    "show_in_menu": True,
                },
            )
            if cat_created:
                _attach_static_image(cat, "image", img_path, f"sample-cat-{slug}.jpg")
            categories[slug] = cat

        # 7. Brands (clearly marked as sample)
        brand_specs = [
            ("Sample Leather Studio", "sample-leather-studio"),
            ("Sample Watch House", "sample-watch-house"),
            ("Sample Atelier", "sample-atelier"),
            ("Sample Footwear Co", "sample-footwear-co"),
        ]
        brands = {}
        for name, slug in brand_specs:
            brand, _ = Brand.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "description": "Sample brand for testing.", "is_active": True},
            )
            brands[slug] = brand

        # 8. Products (includes Available, Reserved, Sold, and 1 Draft to test hiding)
        product_specs = [
            {
                "slug": "sample-caramel-top-handle-bag",
                "name": "[Sample] Caramel Top-Handle Bag",
                "category": "handbags",
                "brand": "sample-leather-studio",
                "description": "Sample item for testing. Warm caramel leather bag with clean stitching and structured base.",
                "price": Decimal("48000.00"),
                "condition": Product.Condition.LIKE_NEW,
                "status": Product.Status.AVAILABLE,
                "is_featured": True,
                "image": "images/category-handbags.jpg",
            },
            {
                "slug": "sample-champagne-dial-watch",
                "name": "[Sample] Champagne Dial Dress Watch",
                "category": "watches",
                "brand": "sample-watch-house",
                "description": "Sample item for testing. Classic dress watch with a brushed gold bezel and dark leather strap.",
                "price": Decimal("72500.00"),
                "condition": Product.Condition.EXCELLENT,
                "status": Product.Status.AVAILABLE,
                "is_featured": True,
                "image": "images/category-watches.jpg",
            },
            {
                "slug": "sample-ivory-cashmere-trench",
                "name": "[Sample] Ivory Cashmere Trench Coat",
                "category": "clothes",
                "brand": "sample-atelier",
                "description": "Sample item for testing. Soft ivory trench coat tailored for a relaxed, timeless fit.",
                "price": Decimal("39000.00"),
                "condition": Product.Condition.VERY_GOOD,
                "status": Product.Status.RESERVED,
                "is_featured": True,
                "image": "images/category-apparel.jpg",
            },
            {
                "slug": "sample-black-slingback-heels",
                "name": "[Sample] Black Leather Slingback Heels",
                "category": "shoes",
                "brand": "sample-footwear-co",
                "description": "Sample item for testing. Smooth black leather heels with a low sculptural heel.",
                "price": Decimal("24500.00"),
                "condition": Product.Condition.EXCELLENT,
                "status": Product.Status.AVAILABLE,
                "is_featured": True,
                "image": "images/category-footwear.jpg",
            },
            {
                "slug": "sample-sold-beige-tote",
                "name": "[Sample] Structured Beige Tote",
                "category": "handbags",
                "brand": "sample-leather-studio",
                "description": "Sample item marked Sold to show how sold items appear in the shop.",
                "price": Decimal("51000.00"),
                "condition": Product.Condition.GOOD,
                "status": Product.Status.SOLD,
                "is_featured": False,
                "image": "images/hero-luxury.jpg",
            },
            {
                "slug": "sample-draft-hidden-bag",
                "name": "[Sample] Draft Hidden Bag",
                "category": "handbags",
                "brand": "sample-leather-studio",
                "description": "Sample Draft item. Visitors must never see this product.",
                "price": Decimal("60000.00"),
                "condition": Product.Condition.EXCELLENT,
                "status": Product.Status.DRAFT,
                "is_featured": True,
                "image": "images/category-handbags.jpg",
            },
        ]

        created_count = 0
        for spec in product_specs:
            product, p_created = Product.objects.get_or_create(
                slug=spec["slug"],
                defaults={
                    "name": spec["name"],
                    "category": categories[spec["category"]],
                    "brand": brands[spec["brand"]],
                    "description": spec["description"],
                    "price": spec["price"],
                    "condition": spec["condition"],
                    "status": spec["status"],
                    "is_featured": spec["is_featured"],
                },
            )
            if p_created:
                created_count += 1
                img_obj = ProductImage(
                    product=product,
                    alt_text=spec["name"],
                    is_primary=True,
                    sort_order=1,
                )
                _attach_static_image(img_obj, "image", spec["image"], f"{spec['slug']}.jpg")
                img_obj.save()

        self.stdout.write(
            self.style.SUCCESS(f"Sample data ready ({created_count} new sample product(s) created).")
        )
