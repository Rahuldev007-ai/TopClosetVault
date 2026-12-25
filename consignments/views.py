"""Seller views: submit item, save draft, My Items, detail, accept/reject offer, withdraw, private bill."""
import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import ConsignmentItemForm, validate_photo_list
from .models import ConsignmentItem, ConsignmentPhoto, SellerEarning
from .services import ConsignmentError, MAX_PHOTOS, MIN_PHOTOS, transition_item_status


@login_required
def my_items(request: HttpRequest) -> HttpResponse:
    items = list(
        ConsignmentItem.objects.filter(seller=request.user)
        .select_related("category", "brand", "linked_product")
        .prefetch_related("photos")
    )
    earnings = list(SellerEarning.objects.filter(seller=request.user).select_related("item"))
    return render(request, "consignments/my_items.html", {"items": items, "earnings": earnings})


@login_required
def my_items_partial(request: HttpRequest) -> HttpResponse:
    items = list(
        ConsignmentItem.objects.filter(seller=request.user)
        .select_related("category", "brand", "linked_product")
        .prefetch_related("photos")
    )
    return render(request, "consignments/partials/my_items_list.html", {"items": items})


@login_required
def item_create(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = ConsignmentItemForm(request.POST, request.FILES)
        photos = request.FILES.getlist("photos")
        action = request.POST.get("action", "draft")
        photo_errors = validate_photo_list(photos)

        if len(photos) > MAX_PHOTOS:
            photo_errors.append(f"Please upload at most {MAX_PHOTOS} photos.")
        if action == "submit" and len(photos) < MIN_PHOTOS:
            photo_errors.append(f"Please upload at least {MIN_PHOTOS} photos to submit your item.")

        if form.is_valid() and not photo_errors:
            item = form.save(commit=False)
            item.seller = request.user
            item.status = ConsignmentItem.Status.DRAFT
            item.save()

            for photo in photos:
                ConsignmentPhoto.objects.create(item=item, image=photo)

            if action == "submit":
                try:
                    transition_item_status(item, ConsignmentItem.Status.SUBMITTED, actor=request.user, note="Seller submitted item.")
                    messages.success(request, "Your item has been submitted for review!")
                except ConsignmentError as exc:
                    messages.warning(request, f"Saved as draft: {exc}")
            else:
                messages.success(request, "Saved as draft. You can finish and submit it later.")
            return redirect("consignments:detail", pk=item.pk)

        for err in photo_errors:
            messages.error(request, err)
        if not form.is_valid():
            messages.error(request, "Please fix the marked fields and try again.")
    else:
        form = ConsignmentItemForm()

    return render(
        request,
        "consignments/item_form.html",
        {"form": form, "title": "Sell an Item", "min_photos": MIN_PHOTOS, "max_photos": MAX_PHOTOS},
    )


@login_required
def item_edit(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(ConsignmentItem, pk=pk, seller=request.user)
    if not item.can_edit:
        messages.error(request, "You can only edit an item while it is a Draft or Needs More Details.")
        return redirect("consignments:detail", pk=item.pk)

    if request.method == "POST":
        form = ConsignmentItemForm(request.POST, request.FILES, instance=item)
        photos = request.FILES.getlist("photos")
        action = request.POST.get("action", "draft")
        photo_errors = validate_photo_list(photos)
        total_photos = item.photos.count() + len(photos)

        if total_photos > MAX_PHOTOS:
            photo_errors.append(f"You can have at most {MAX_PHOTOS} photos total.")
        if action == "submit" and total_photos < MIN_PHOTOS:
            photo_errors.append(f"Please upload at least {MIN_PHOTOS} photos before submitting.")

        if form.is_valid() and not photo_errors:
            form.save()
            for photo in photos:
                ConsignmentPhoto.objects.create(item=item, image=photo)
            if action == "submit":
                try:
                    transition_item_status(item, ConsignmentItem.Status.SUBMITTED, actor=request.user, note="Seller submitted updated details.")
                    messages.success(request, "Your item has been submitted for review!")
                except ConsignmentError as exc:
                    messages.warning(request, str(exc))
            else:
                messages.success(request, "Changes saved.")
            return redirect("consignments:detail", pk=item.pk)

        for err in photo_errors:
            messages.error(request, err)
    else:
        form = ConsignmentItemForm(instance=item)

    return render(
        request,
        "consignments/item_form.html",
        {
            "form": form,
            "item": item,
            "title": "Edit Your Item",
            "min_photos": MIN_PHOTOS,
            "max_photos": MAX_PHOTOS,
        },
    )


@login_required
def item_detail(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(
        ConsignmentItem.objects.select_related("category", "brand", "linked_product").prefetch_related(
            "photos", "history"
        ),
        pk=pk,
        seller=request.user,
    )
    return render(request, "consignments/item_detail.html", {"item": item})


@login_required
def item_detail_partial(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(
        ConsignmentItem.objects.select_related("category", "brand", "linked_product").prefetch_related(
            "photos", "history"
        ),
        pk=pk,
        seller=request.user,
    )
    return render(request, "consignments/partials/item_detail_body.html", {"item": item})


@login_required
@require_POST
def item_submit(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(ConsignmentItem, pk=pk, seller=request.user)
    try:
        transition_item_status(item, ConsignmentItem.Status.SUBMITTED, actor=request.user, note="Seller submitted item.")
        messages.success(request, "Your item has been submitted for review!")
    except ConsignmentError as exc:
        messages.error(request, str(exc))
    return redirect("consignments:detail", pk=item.pk)


@login_required
@require_POST
def item_accept_offer(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(ConsignmentItem, pk=pk, seller=request.user)
    try:
        transition_item_status(item, ConsignmentItem.Status.ACCEPTED, actor=request.user, note="Seller accepted the offer.")
        messages.success(request, "You accepted the offer! Our team will list your item soon.")
    except ConsignmentError as exc:
        messages.error(request, str(exc))
    return redirect("consignments:detail", pk=item.pk)


@login_required
@require_POST
def item_reject_offer(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(ConsignmentItem, pk=pk, seller=request.user)
    try:
        transition_item_status(
            item,
            ConsignmentItem.Status.REJECTED,
            actor=request.user,
            note="Seller declined the price offer.",
        )
        messages.info(request, "You declined the price offer.")
    except ConsignmentError as exc:
        messages.error(request, str(exc))
    return redirect("consignments:detail", pk=item.pk)


@login_required
@require_POST
def item_withdraw(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(ConsignmentItem, pk=pk, seller=request.user)
    if not item.can_withdraw:
        messages.error(request, "This item cannot be withdrawn after it is listed.")
        return redirect("consignments:detail", pk=item.pk)
    try:
        transition_item_status(item, ConsignmentItem.Status.WITHDRAWN, actor=request.user, note="Withdrawn by seller.")
        messages.success(request, "Your item has been withdrawn.")
    except ConsignmentError as exc:
        messages.error(request, str(exc))
    return redirect("consignments:detail", pk=item.pk)


@login_required
def private_bill_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Serve purchase bills ONLY to the owning seller or staff."""
    item = get_object_or_404(ConsignmentItem, pk=pk)
    if request.user != item.seller and not request.user.is_staff:
        return HttpResponse("Not allowed.", status=403)
    if not item.purchase_bill:
        raise Http404("No purchase bill uploaded.")
    content_type, _ = mimetypes.guess_type(item.purchase_bill.name)
    response = FileResponse(
        item.purchase_bill.open("rb"),
        content_type=content_type or "application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response
