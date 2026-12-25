"""Manual staff authenticity check records."""
from django.conf import settings
from django.db import models


class AuthenticityCheck(models.Model):
    class Result(models.TextChoices):
        PASS = "pass", "Pass"
        FAIL = "fail", "Fail"
        NEED_MORE_DETAILS = "need_more_details", "Need More Details"

    item = models.OneToOneField(
        "consignments.ConsignmentItem",
        on_delete=models.CASCADE,
        related_name="authenticity_check",
    )
    result = models.CharField(
        "Result",
        max_length=25,
        choices=Result.choices,
        help_text="Manual check done by staff (not automatic or AI).",
    )
    notes = models.TextField("Staff notes", blank=True)
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    checked_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Authenticity check"
        verbose_name_plural = "Authenticity checks"

    def __str__(self) -> str:
        return f"{self.item.title} — {self.get_result_display()}"
