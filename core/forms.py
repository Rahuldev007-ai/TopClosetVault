"""Simple, friendly forms with clear validation and spam protection."""
from django import forms

from .models import ContactMessage
from .validators import validate_indian_phone_number


class ContactForm(forms.ModelForm):
    """Contact form with honeypot spam check and friendly error messages."""

    # Hidden spam trap: real visitors leave this empty.
    website = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={
                "tabindex": "-1",
                "autocomplete": "off",
                "aria-hidden": "true",
            }
        ),
    )

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "subject", "message"]
        labels = {
            "name": "Your name",
            "email": "Email address",
            "phone": "Mobile number (optional)",
            "subject": "Topic",
            "message": "Your message",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "Enter your full name",
                    "required": True,
                    "maxlength": 120,
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "you@example.com",
                    "required": True,
                    "maxlength": 254,
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "10-digit mobile number, e.g. 9876543210",
                    "inputmode": "tel",
                    "maxlength": 16,
                    "pattern": r"^(\+91[\s\-]?)?[6-9][0-9]{9}$",
                }
            ),
            "subject": forms.TextInput(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "How can we help?",
                    "required": True,
                    "maxlength": 160,
                }
            ),
            "message": forms.Textarea(
                attrs={
                    "class": "form-control tcv-input",
                    "placeholder": "Write your question or message here...",
                    "rows": 5,
                    "required": True,
                    "minlength": 10,
                }
            ),
        }
        error_messages = {
            "name": {"required": "Please enter your name."},
            "email": {
                "required": "Please enter your email address.",
                "invalid": "Enter a valid email address, like name@example.com.",
            },
            "subject": {"required": "Please enter a topic for your message."},
            "message": {"required": "Please write a short message before sending."},
        }

    def clean_name(self):
        value = (self.cleaned_data.get("name") or "").strip()
        if len(value) < 2:
            raise forms.ValidationError("Please enter your name (at least 2 letters).")
        return value

    def clean_phone(self):
        value = (self.cleaned_data.get("phone") or "").strip()
        if value:
            validate_indian_phone_number(value)
        return value

    def clean_message(self):
        value = (self.cleaned_data.get("message") or "").strip()
        if len(value) < 10:
            raise forms.ValidationError("Please write at least 10 characters so we can help you better.")
        return value

    def clean_website(self):
        value = (self.cleaned_data.get("website") or "").strip()
        if value:
            raise forms.ValidationError("Spam check failed. Please leave this field empty.")
        return value
