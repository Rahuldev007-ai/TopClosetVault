from django.core.management.base import BaseCommand

from orders.razorpay_service import release_expired_reservations


class Command(BaseCommand):
    help = "Release products held by unpaid online orders past the 15-minute reservation window."

    def handle(self, *args, **options):
        count = release_expired_reservations()
        self.stdout.write(self.style.SUCCESS(f"Released {count} expired order reservation(s)."))
