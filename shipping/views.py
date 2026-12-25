"""Public shipping info + PIN code checker, and private seller inbound shipping form."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from consignments.models import ConsignmentItem
from core.validators import validate_indian_pincode

from .models import ConsignmentShipment, ShippingSettings, validate_safe_tracking_url
from .services import is_pincode_serviceable


def index(request: HttpRequest) -> HttpResponse:
    """Show shipping charges and let visitors check if their PIN code is serviceable."""
    cfg = ShippingSettings.load()
    checked_pin = (request.GET.get("pincode") or "").strip()
    pin_result = None
    pin_error = ""

    if checked_pin:
        try:
            validate_indian_pincode(checked_pin)
            pin_result = is_pincode_serviceable(checked_pin)
        except ValidationError as exc:
            pin_error = str(exc.messages[0])

    return render(
        request,
        "shipping/info.html",
        {
            "settings_obj": cfg,
            "checked_pin": checked_pin,
            "pin_result": pin_result,
            "pin_error": pin_error,
        },
    )


@login_required
def seller_dispatch(request: HttpRequest, item_id: int) -> HttpResponse:
    """Allow a seller to add courier & tracking info for their own item."""
    item = get_object_or_404(ConsignmentItem, pk=item_id, seller=request.user)
    shipment, _ = ConsignmentShipment.objects.get_or_create(
        item=item,
        direction=ConsignmentShipment.Direction.INBOUND,
    )

    if request.method == "POST":
        courier = (request.POST.get("courier_name") or "").strip()
        tracking_no = (request.POST.get("tracking_number") or "").strip()
        tracking_url = (request.POST.get("tracking_url") or "").strip()

        if not courier or not tracking_no:
            messages.error(request, "Please enter both courier name and tracking number.")
        else:
            try:
                validate_safe_tracking_url(tracking_url)
                shipment.courier_name = courier
                shipment.tracking_number = tracking_no
                shipment.tracking_url = tracking_url
                shipment.status = ConsignmentShipment.Status.SENT
                shipment.save()
                messages.success(request, "Shipping details saved.")
                return redirect("consignments:detail", pk=item.pk)
            except ValidationError as exc:
                messages.error(request, str(exc.messages[0]))

    return render(request, "shipping/seller_dispatch.html", {"item": item, "shipment": shipment})
