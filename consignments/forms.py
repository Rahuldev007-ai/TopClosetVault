"""Simple-English seller form with 3-to-8 photo validation."""
from django import forms

from core.validators import validate_image_upload

from .models import ConsignmentItem


class ConsignmentItemForm(forms.ModelForm):
    class Meta:
        model = ConsignmentItem
        fields = ("category", "brand", "title", "description", "condition", "expected_price", "purchase_bill")
        labels = {
            "category": "Category",
            "brand": "Brand",
            "title": "Item name",
            "description": "Description",
            "condition": "Condition",
            "expected_price": "Price you expect (INR)",
            "purchase_bill": "Purchase bill (optional, private)",
        }
        widgets = {
            "category": forms.Select(attrs={"class": "form-select tcv-input", "required": True}),
            "brand": forms.Select(attrs={"class": "form-select tcv-input", "required": True}),
            "title": forms.TextInput(attrs={"class": "form-control tcv-input", "required": True, "placeholder": "Example: Caramel Leather Handbag"}),
            "description": forms.Textarea(attrs={"class": "form-control tcv-input", "rows": 4, "required": True, "placeholder": "Describe size, color, age, and any marks."}),
            "condition": forms.Select(attrs={"class": "form-select tcv-input", "required": True}),
            "expected_price": forms.NumberInput(attrs={"class": "form-control tcv-input", "min": "1", "step": "1", "required": True}),
            "purchase_bill": forms.ClearableFileInput(attrs={"class": "form-control tcv-input", "accept": ".pdf,.jpg,.jpeg,.png,.webp"}),
        }


def validate_photo_list(files) -> list[str]:
    """Validate uploaded photos using the reusable real-image validator."""
    errors = []
    for f in files:
        try:
            validate_image_upload(f)
        except Exception as exc:
            errors.append(f"{f.name}: {exc}")
    return errors
