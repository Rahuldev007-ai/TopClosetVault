"""Simple-English account forms with browser and server checks."""
import re

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import (
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)
from django.utils.text import slugify

from core.validators import validate_indian_phone_number, validate_indian_pincode

from .models import Address

User = get_user_model()


def _make_unique_username(email: str) -> str:
    local = re.sub(r"[^a-z0-9_]+", "", slugify(email.split("@")[0]).replace("-", "_")) or "member"
    candidate = local[:24]
    counter = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix = f"_{counter}"
        candidate = f"{local[: 24 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


class SignUpForm(UserCreationForm):
    """Sign up with name, email, optional Indian mobile number, and password."""

    first_name = forms.CharField(
        label="Full name",
        max_length=120,
        required=True,
        error_messages={"required": "Please enter your name."},
        widget=forms.TextInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "Your full name",
                "required": True,
                "autocomplete": "name",
            }
        ),
    )
    email = forms.EmailField(
        label="Email address",
        required=True,
        error_messages={
            "required": "Please enter your email address.",
            "invalid": "Enter a valid email address, like name@example.com.",
        },
        widget=forms.EmailInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "you@example.com",
                "required": True,
                "autocomplete": "email",
            }
        ),
    )
    phone = forms.CharField(
        label="Mobile number (optional)",
        max_length=16,
        required=False,
        validators=[validate_indian_phone_number],
        widget=forms.TextInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "10-digit mobile number",
                "inputmode": "tel",
                "pattern": r"^(\+91[\s\-]?)?[6-9][0-9]{9}$",
                "autocomplete": "tel",
            }
        ),
    )
    password1 = forms.CharField(
        label="Password",
        strip=False,
        error_messages={"required": "Please create a password."},
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "Create a strong password",
                "required": True,
                "minlength": 8,
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        error_messages={"required": "Please type your password again."},
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "Type your password again",
                "required": True,
                "minlength": 8,
                "autocomplete": "new-password",
            }
        ),
    )

    class Meta:
        model = User
        fields = ("first_name", "email", "phone")

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This email is already registered. Please log in or use another email."
            )
        return email

    def clean_phone(self):
        return (self.cleaned_data.get("phone") or "").strip()

    def save(self, commit=True):
        user = super().save(commit=False)
        full_name = (self.cleaned_data.get("first_name") or "").strip()
        parts = full_name.split(None, 1)
        user.first_name = parts[0]
        user.last_name = parts[1] if len(parts) > 1 else ""
        user.email = self.cleaned_data["email"]
        user.phone = self.cleaned_data.get("phone", "")
        user.username = _make_unique_username(user.email)
        if commit:
            user.save()
        return user


class EmailLoginForm(forms.Form):
    """Log in using email address and password."""

    email = forms.EmailField(
        label="Email address",
        required=True,
        error_messages={
            "required": "Please enter your email address.",
            "invalid": "Enter a valid email address, like name@example.com.",
        },
        widget=forms.EmailInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "you@example.com",
                "required": True,
                "autocomplete": "email",
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        required=True,
        error_messages={"required": "Please enter your password."},
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "Enter your password",
                "required": True,
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get("email") or "").strip().lower()
        password = cleaned.get("password")
        if email and password:
            user = authenticate(self.request, username=email, password=password)
            if user is None:
                existing = User.objects.filter(email__iexact=email).first()
                if existing and not existing.is_active:
                    raise forms.ValidationError(
                        "Your account is blocked. Please contact support."
                    )
                raise forms.ValidationError(
                    "Wrong email or password. Please check and try again."
                )
            self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache


class ProfileForm(forms.ModelForm):
    """Edit name, email, and optional mobile number."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone")
        labels = {
            "first_name": "First name",
            "last_name": "Last name",
            "email": "Email address",
            "phone": "Mobile number (optional)",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control tcv-input", "required": True}),
            "last_name": forms.TextInput(attrs={"class": "form-control tcv-input"}),
            "email": forms.EmailInput(attrs={"class": "form-control tcv-input", "required": True}),
            "phone": forms.TextInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "10-digit mobile number",
                    "inputmode": "tel",
                    "pattern": r"^(\+91[\s\-]?)?[6-9][0-9]{9}$",
                }
            ),
        }

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        qs = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("This email is already used by another account.")
        return email


class AddressForm(forms.ModelForm):
    """Add or edit a delivery address with Indian mobile and PIN code checks."""

    class Meta:
        model = Address
        fields = ("label", "full_name", "phone", "street", "city", "state", "pincode", "is_default")
        labels = {
            "label": "Address name",
            "full_name": "Full name",
            "phone": "Mobile number",
            "street": "House number and street",
            "city": "City",
            "state": "State",
            "pincode": "PIN code",
            "is_default": "Use as my default address",
        }
        widgets = {
            "label": forms.TextInput(attrs={"class": "form-control tcv-input", "placeholder": "Home or Work", "required": True}),
            "full_name": forms.TextInput(attrs={"class": "form-control tcv-input", "required": True}),
            "phone": forms.TextInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "10-digit mobile number",
                    "required": True,
                    "inputmode": "tel",
                    "pattern": r"^(\+91[\s\-]?)?[6-9][0-9]{9}$",
                }
            ),
            "street": forms.TextInput(attrs={"class": "form-control tcv-input", "required": True}),
            "city": forms.TextInput(attrs={"class": "form-control tcv-input", "required": True}),
            "state": forms.TextInput(attrs={"class": "form-control tcv-input", "required": True}),
            "pincode": forms.TextInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "6-digit PIN code",
                    "required": True,
                    "inputmode": "numeric",
                    "maxlength": 6,
                    "pattern": r"^[1-9][0-9]{5}$",
                }
            ),
            "is_default": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_phone(self):
        value = (self.cleaned_data.get("phone") or "").strip()
        validate_indian_phone_number(value)
        return value

    def clean_pincode(self):
        value = (self.cleaned_data.get("pincode") or "").strip()
        validate_indian_pincode(value)
        return value


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Current password"
        self.fields["new_password1"].label = "New password"
        self.fields["new_password2"].label = "Confirm new password"
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control tcv-input", "required": True})


class StyledPasswordResetForm(PasswordResetForm):
    email = forms.EmailField(
        label="Email address",
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "class": "form-control tcv-input",
                "placeholder": "Enter your account email",
                "required": True,
                "autocomplete": "email",
            }
        ),
    )


class StyledSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "New password"
        self.fields["new_password2"].label = "Confirm new password"
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control tcv-input", "required": True})
