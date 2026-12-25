"""Official Razorpay Test Mode helper functions."""
import razorpay
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from catalog.models import Product
from core.realtime import broadcast_public_update, broadcast_user_order_update

from .models import Order, Payment


class PaymentError(Exception):
    """Friendly error shown to the user or staff."""


def get_razorpay_client():
    key_id = getattr(settings, "RAZORPAY_KEY_ID", "").strip()
    key_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "").strip()
    if not key_id or not key_secret:
        raise PaymentError("Online payment is not set up yet. Please choose Cash on Delivery.")
    if not key_id.startswith("rzp_test_"):
        raise ImproperlyConfigured("Only Razorpay TEST keys starting with 'rzp_test_' are allowed.")
    return razorpay.Client(auth=(key_id, key_secret))


def create_razorpay_order(order: Order) -> Payment:
    """Create a Razorpay order on the server using the server-calculated paise amount."""
    client = get_razorpay_client()
    payload = {
        "amount": order.amount_paise,
        "currency": "INR",
        "receipt": order.order_number,
        "notes": {"order_number": order.order_number},
    }
    rzp_order = client.order.create(data=payload)
    payment = Payment.objects.create(
        order=order,
        razorpay_order_id=rzp_order["id"],
        amount_paise=order.amount_paise,
        currency="INR",
        status=Payment.Status.CREATED,
    )
    return payment


def verify_and_mark_paid(
    *,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    paid_amount_paise: int | None = None,
    verify_signature: bool = True,
) -> Order:
    """Verify Razorpay signature and amount, then mark the order Paid safely."""
    payment = Payment.objects.select_related("order").filter(razorpay_order_id=razorpay_order_id).first()
    if not payment:
        raise PaymentError("Payment record not found.")

    if verify_signature:
        client = get_razorpay_client()
        try:
            client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": razorpay_order_id,
                    "razorpay_payment_id": razorpay_payment_id,
                    "razorpay_signature": razorpay_signature,
                }
            )
        except Exception as exc:
            raise PaymentError("Payment signature check failed. Please do not worry — contact support if money was taken.") from exc

    if paid_amount_paise is not None and int(paid_amount_paise) != int(payment.amount_paise):
        raise PaymentError("Payment amount did not match the order total.")

    with transaction.atomic():
        locked_payment = Payment.objects.select_for_update().get(pk=payment.pk)
        locked_order = Order.objects.select_for_update().get(pk=payment.order_id)

        # Already paid or refunded: ignore repeated call safely.
        if locked_order.payment_status in {Order.PaymentStatus.PAID, Order.PaymentStatus.REFUNDED}:
            return locked_order

        # Check if the order was cancelled / expired and items were already sold to someone else.
        late_conflict = False
        if locked_order.status == Order.Status.CANCELLED:
            product_ids = list(
                locked_order.items.exclude(product_id__isnull=True).values_list("product_id", flat=True)
            )
            for pid in product_ids:
                re_reserved = Product.objects.filter(pk=pid, status=Product.Status.AVAILABLE).update(
                    status=Product.Status.RESERVED
                )
                if re_reserved != 1:
                    late_conflict = True
                    break

        locked_payment.razorpay_payment_id = razorpay_payment_id
        if razorpay_signature:
            locked_payment.razorpay_signature = razorpay_signature

        if late_conflict:
            locked_payment.status = Payment.Status.REFUND_NEEDED
            locked_order.payment_status = Order.PaymentStatus.REFUND_NEEDED
        else:
            locked_payment.status = Payment.Status.PAID
            locked_order.payment_status = Order.PaymentStatus.PAID
            locked_order.reservation_expires_at = None
            if locked_order.status == Order.Status.CANCELLED:
                locked_order.status = Order.Status.PLACED

        locked_payment.save()
        locked_order.save()

    broadcast_public_update("product", action="payment_updated")
    broadcast_user_order_update(
        user_id=locked_order.user_id,
        order_number=locked_order.order_number,
        status=locked_order.status,
    )
    return locked_order


def mark_payment_failed(razorpay_order_id: str, reason: str = "") -> Order | None:
    """Mark an unpaid payment as Failed. A Paid order must NEVER change back to Failed."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().filter(razorpay_order_id=razorpay_order_id).first()
        if not payment:
            return None
        order = Order.objects.select_for_update().get(pk=payment.order_id)

        if order.payment_status in {
            Order.PaymentStatus.PAID,
            Order.PaymentStatus.REFUND_NEEDED,
            Order.PaymentStatus.REFUNDED,
        }:
            return order

        payment.status = Payment.Status.FAILED
        payment.failure_reason = (reason or "")[:255]
        payment.save()

        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=["payment_status", "updated_at"])

    broadcast_user_order_update(
        user_id=order.user_id,
        order_number=order.order_number,
        status=order.status,
    )
    return order


def verify_webhook_signature(raw_body: bytes, signature_header: str) -> None:
    secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "").strip()
    if not secret:
        raise PaymentError("Webhook secret is not configured.")
    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID or "rzp_test_placeholder", settings.RAZORPAY_KEY_SECRET or "placeholder"))
    try:
        client.utility.verify_webhook_signature(raw_body.decode("utf-8"), signature_header, secret)
    except Exception as exc:
        raise PaymentError("Invalid webhook signature.") from exc


def refund_paid_payment(payment: Payment) -> Payment:
    """Issue a one-time full refund through the Razorpay test API."""
    with transaction.atomic():
        locked_payment = Payment.objects.select_for_update().get(pk=payment.pk)
        locked_order = Order.objects.select_for_update().get(pk=locked_payment.order_id)

        if locked_payment.refund_id or locked_payment.status == Payment.Status.REFUNDED:
            raise PaymentError("This payment has already been refunded.")
        if locked_payment.status not in {Payment.Status.PAID, Payment.Status.REFUND_NEEDED}:
            raise PaymentError("Only paid or refund-needed payments can be refunded.")
        if not locked_payment.razorpay_payment_id:
            raise PaymentError("Missing Razorpay payment ID.")

        client = get_razorpay_client()
        refund = client.payment.refund(
            locked_payment.razorpay_payment_id,
            {"amount": locked_payment.amount_paise},
        )

        locked_payment.refund_id = refund.get("id", "refunded")
        locked_payment.refunded_at = timezone.now()
        locked_payment.status = Payment.Status.REFUNDED
        locked_payment.save()

        locked_order.payment_status = Order.PaymentStatus.REFUNDED
        locked_order.save(update_fields=["payment_status", "updated_at"])

    broadcast_user_order_update(
        user_id=locked_order.user_id,
        order_number=locked_order.order_number,
        status=locked_order.status,
    )
    return locked_payment


def release_expired_reservations() -> int:
    """Release products held by unpaid online orders whose 15-minute timer expired."""
    now = timezone.now()
    expired_orders = list(
        Order.objects.filter(
            payment_method=Order.PaymentMethod.ONLINE,
            payment_status__in=[Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED],
            status=Order.Status.PLACED,
            reservation_expires_at__isnull=False,
            reservation_expires_at__lte=now,
        )
    )
    released = 0
    for order in expired_orders:
        with transaction.atomic():
            locked = Order.objects.select_for_update().get(pk=order.pk)
            if locked.payment_status in {
                Order.PaymentStatus.PAID,
                Order.PaymentStatus.REFUND_NEEDED,
                Order.PaymentStatus.REFUNDED,
            }:
                continue
            if locked.status == Order.Status.CANCELLED:
                continue
            locked.status = Order.Status.CANCELLED
            locked.payment_status = Order.PaymentStatus.FAILED
            locked.save(update_fields=["status", "payment_status", "updated_at"])
            product_ids = list(
                locked.items.exclude(product_id__isnull=True).values_list("product_id", flat=True)
            )
            if product_ids:
                Product.objects.filter(pk__in=product_ids, status=Product.Status.RESERVED).update(
                    status=Product.Status.AVAILABLE
                )
            released += 1
        broadcast_user_order_update(
            user_id=locked.user_id,
            order_number=locked.order_number,
            status=locked.status,
        )
    if released:
        broadcast_public_update("product", action="reservation_expired")
    return released
