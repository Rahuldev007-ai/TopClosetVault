"""Django ModelForms used exclusively inside /panel/ with Bootstrap styling and clear errors."""
from django import forms
from django.contrib.auth import get_user_model

from authenticity.models import AuthenticityCheck
from catalog.models import Brand, Category, Product, ProductImage
from core.models import FAQ, HomeBanner, HowItWorksStep, SiteSettings, TrustPoint
from shipping.models import OrderShipment, ServiceablePincode, ShippingSettings
from valuation.models import ValuationOffer

User = get_user_model()


def _style(form):
    for field in form.fields.values():
        w = field.widget
        if isinstance(w, forms.CheckboxInput):
            w.attrs.setdefault("class", "form-check-input")
        elif isinstance(w, forms.Select):
            w.attrs.setdefault("class", "form-select form-select-sm")
        else:
            w.attrs.setdefault("class", "form-control form-control-sm")
    return form


class ProductPanelForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ("name", "category", "brand", "description", "price", "condition", "status", "is_featured")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class ProductImagePanelForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ("image", "alt_text", "is_primary", "sort_order")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class CategoryPanelForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ("name", "description", "image", "sort_order", "show_in_menu", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class BrandPanelForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ("name", "description", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class UserPanelForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone", "is_active", "is_staff")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class SiteSettingsPanelForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = (
            "site_name",
            "tagline",
            "logo",
            "contact_email",
            "contact_phone",
            "contact_address",
            "instagram_url",
            "facebook_url",
            "x_url",
            "footer_note",
        )
        widgets = {"contact_address": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class HomeBannerPanelForm(forms.ModelForm):
    class Meta:
        model = HomeBanner
        fields = (
            "label",
            "title",
            "subtitle",
            "image",
            "primary_button_text",
            "primary_button_url",
            "secondary_button_text",
            "secondary_button_url",
            "sort_order",
            "is_active",
        )
        widgets = {"subtitle": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class StepPanelForm(forms.ModelForm):
    class Meta:
        model = HowItWorksStep
        fields = ("step_number", "title", "description", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class TrustPointPanelForm(forms.ModelForm):
    class Meta:
        model = TrustPoint
        fields = ("title", "description", "sort_order", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class FAQPanelForm(forms.ModelForm):
    class Meta:
        model = FAQ
        fields = ("question", "answer", "sort_order", "is_active")
        widgets = {"answer": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class ShippingSettingsPanelForm(forms.ModelForm):
    class Meta:
        model = ShippingSettings
        fields = ("flat_charge", "free_shipping_above")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class PincodePanelForm(forms.ModelForm):
    class Meta:
        model = ServiceablePincode
        fields = ("pincode", "city", "state", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class OrderShipmentPanelForm(forms.ModelForm):
    class Meta:
        model = OrderShipment
        fields = ("courier_name", "tracking_number", "tracking_url", "expected_delivery_date", "status")
        widgets = {"expected_delivery_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class AuthenticityPanelForm(forms.ModelForm):
    class Meta:
        model = AuthenticityCheck
        fields = ("result", "notes")
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class ValuationPanelForm(forms.ModelForm):
    class Meta:
        model = ValuationOffer
        fields = ("suggested_price", "commission_percent", "offer_expires_at", "notes")
        widgets = {
            "offer_expires_at": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)
