from django.contrib import admin

from .models import AuthenticityCheck


@admin.register(AuthenticityCheck)
class AuthenticityCheckAdmin(admin.ModelAdmin):
    list_display = ("item", "result", "checked_by", "checked_at")
    list_filter = ("result", "checked_at")
    search_fields = ("item__title", "notes")
