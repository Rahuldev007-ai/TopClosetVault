from django.contrib import admin

from .models import ValuationOffer


@admin.register(ValuationOffer)
class ValuationOfferAdmin(admin.ModelAdmin):
    list_display = ("item", "suggested_price", "commission_percent", "offer_expires_at", "offered_by", "offered_at")
    list_filter = ("offer_expires_at", "offered_at")
    search_fields = ("item__title", "notes")
