"""Business rules for consignment status transitions, listing, and seller earnings."""
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from authenticity.models import AuthenticityCheck
from catalog.models import Product, ProductImage
from core.realtime import (
    broadcast_admin_consignment_notification,
    broadcast_public_update,
    broadcast_user_consignment_update,
)

from .models import ConsignmentItem, ConsignmentStatusHistory, SellerEarning

MIN_PHOTOS = 3
MAX_PHOTOS = 8


class ConsignmentError(Exception):
    """Friendly error shown to seller or staff."""


def transition_item_status(
    item: ConsignmentItem,
    new_status: str,
    *,
    actor=None,
    note: str = "",
) -> ConsignmentItem:
    """Validate and apply a status change, keeping a history entry."""
    if new_status in {ConsignmentItem.Status.REJECTED, ConsignmentItem.Status.NEEDS_DETAILS}:
        if not (note or "").strip():
            raise ConsignmentError("Please add a short reason before rejecting or asking for more details.")

    with transaction.atomic():
        locked = ConsignmentItem.objects.select_for_update().get(pk=item.pk)
        old_status = locked.status
        if old_status == new_status:
            return locked

        if not locked.can_transition_to(new_status):
            raise ConsignmentError(
                f"Cannot change status from {locked.get_status_display()} to "
                f"{dict(ConsignmentItem.Status.choices).get(new_status, new_status)}."
            )

        if new_status == ConsignmentItem.Status.SUBMITTED:
            photo_count = locked.photos.count()
            if photo_count < MIN_PHOTOS or photo_count > MAX_PHOTOS:
                raise ConsignmentError(f"Please upload between {MIN_PHOTOS} and {MAX_PHOTOS} photos before submitting.")

        if new_status == ConsignmentItem.Status.LISTED:
            check = AuthenticityCheck.objects.filter(item=locked).first()
            if not check or check.result != AuthenticityCheck.Result.PASS:
                raise ConsignmentError("An item cannot be listed unless its authenticity check is Pass.")

        if new_status == ConsignmentItem.Status.PRICE_OFFERED:
            if not hasattr(locked, "valuation_offer"):
                raise ConsignmentError("Add a valuation offer before setting status to Price Offered.")

        locked.status = new_status
        if note:
            locked.staff_note = note.strip()
        locked.save(update_fields=["status", "staff_note", "updated_at"])

        ConsignmentStatusHistory.objects.create(
            item=locked,
            old_status=old_status,
            new_status=new_status,
            changed_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
            note=note.strip(),
        )

    if new_status == ConsignmentItem.Status.SUBMITTED:
        broadcast_admin_consignment_notification(item_id=locked.pk, title=locked.title)

    broadcast_user_consignment_update(
        user_id=locked.seller_id,
        item_id=locked.pk,
        status=locked.status,
    )
    return locked


def create_catalog_product_from_consignment(item: ConsignmentItem, *, actor=None) -> Product:
    """Create exactly one catalog product from an Accepted, authenticity-passed consignment."""
    with transaction.atomic():
        locked = ConsignmentItem.objects.select_for_update().get(pk=item.pk)
        if locked.linked_product_id:
            raise ConsignmentError("A catalog product has already been created for this item.")
        if locked.status != ConsignmentItem.Status.ACCEPTED:
            raise ConsignmentError("Only Accepted items can be listed in the shop.")

        check = AuthenticityCheck.objects.filter(item=locked).first()
        if not check or check.result != AuthenticityCheck.Result.PASS:
            raise ConsignmentError("Cannot list this item because its authenticity check did not pass.")

        offer = getattr(locked, "valuation_offer", None)
        price = offer.suggested_price if offer else locked.expected_price

        product = Product.objects.create(
            name=locked.title,
            category=locked.category,
            brand=locked.brand,
            description=locked.description,
            price=price,
            condition=locked.condition,
            status=Product.Status.AVAILABLE,
        )

        for idx, photo in enumerate(locked.photos.all()):
            try:
                with photo.image.open("rb") as f:
                    data = f.read()
                filename = f"consign-{locked.pk}-{idx + 1}.jpg"
                p_img = ProductImage(
                    product=product,
                    alt_text=locked.title,
                    is_primary=(idx == 0),
                    sort_order=idx + 1,
                )
                p_img.image.save(filename, ContentFile(data), save=True)
            except OSError:
                continue

        old_status = locked.status
        locked.linked_product = product
        locked.status = ConsignmentItem.Status.LISTED
        locked.save(update_fields=["linked_product", "status", "updated_at"])

        ConsignmentStatusHistory.objects.create(
            item=locked,
            old_status=old_status,
            new_status=ConsignmentItem.Status.LISTED,
            changed_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
            note=f"Listed in shop as product #{product.pk}.",
        )

    broadcast_public_update("product", action="consignment_listed")
    broadcast_user_consignment_update(
        user_id=locked.seller_id,
        item_id=locked.pk,
        status=ConsignmentItem.Status.LISTED,
    )
    return product


def record_earning_for_sold_product(product: Product, order_number: str = "") -> SellerEarning | None:
    """When a consignment product's order is delivered, mark it Sold and record seller earnings."""
    item = ConsignmentItem.objects.filter(linked_product=product).first()
    if not item:
        return None

    with transaction.atomic():
        locked = ConsignmentItem.objects.select_for_update().get(pk=item.pk)
        existing = SellerEarning.objects.filter(item=locked).first()
        if existing:
            return existing

        offer = getattr(locked, "valuation_offer", None)
        commission_pct = offer.commission_percent if offer else Decimal("15.00")
        sale_price = product.price
        commission_amt = ((sale_price * commission_pct) / Decimal("100")).quantize(Decimal("0.01"))
        seller_amt = (sale_price - commission_amt).quantize(Decimal("0.01"))

        earning = SellerEarning.objects.create(
            item=locked,
            seller=locked.seller,
            order_number=order_number,
            sale_price=sale_price,
            commission_percent=commission_pct,
            commission_amount=commission_amt,
            seller_amount=seller_amt,
            status=SellerEarning.PayoutStatus.PENDING,
        )

        if locked.status == ConsignmentItem.Status.LISTED:
            old_status = locked.status
            locked.status = ConsignmentItem.Status.SOLD
            locked.save(update_fields=["status", "updated_at"])
            ConsignmentStatusHistory.objects.create(
                item=locked,
                old_status=old_status,
                new_status=ConsignmentItem.Status.SOLD,
                note=f"Sold in order {order_number}.",
            )

    broadcast_user_consignment_update(
        user_id=locked.seller_id,
        item_id=locked.pk,
        status=ConsignmentItem.Status.SOLD,
    )
    return earning


def mark_earning_paid(earning: SellerEarning) -> SellerEarning:
    """Manually mark a seller's earning as Paid (no real money is sent)."""
    if earning.status == SellerEarning.PayoutStatus.PAID:
        return earning
    earning.status = SellerEarning.PayoutStatus.PAID
    earning.paid_at = timezone.now()
    earning.save(update_fields=["status", "paid_at"])
    return earning
