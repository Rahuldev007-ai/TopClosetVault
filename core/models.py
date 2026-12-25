"""Dynamic website content models managed from Django admin."""
from django.db import models

from .validators import validate_image_upload, validate_indian_phone_number


class SiteSettings(models.Model):
    """Single record holding website name, logo, contact info, and footer links."""

    site_name = models.CharField(
        "Website name",
        max_length=120,
        default="TopClosetVault",
        help_text="Shown in the header, browser tab, and footer.",
    )
    tagline = models.CharField(
        "Short tagline",
        max_length=200,
        default="Pre-owned luxury fashion, checked with care.",
        help_text="One short sentence shown in the footer.",
    )
    logo = models.ImageField(
        "Logo image",
        upload_to="products/site/",
        blank=True,
        null=True,
        validators=[validate_image_upload],
        help_text="Optional. JPG, PNG, or WEBP, max 5 MB. If empty, the TCV text badge is shown.",
    )
    contact_email = models.EmailField(
        "Contact email",
        blank=True,
        help_text="Email address shown on the Contact page and footer.",
    )
    contact_phone = models.CharField(
        "Contact mobile number",
        max_length=16,
        blank=True,
        validators=[validate_indian_phone_number],
        help_text="Optional 10-digit Indian mobile number (you can add +91).",
    )
    contact_address = models.TextField(
        "Office address",
        blank=True,
        help_text="Short address or city shown on the Contact page.",
    )
    instagram_url = models.URLField(
        "Instagram link",
        blank=True,
        help_text="Full link starting with https:// (leave blank to hide).",
    )
    facebook_url = models.URLField(
        "Facebook link",
        blank=True,
        help_text="Full link starting with https:// (leave blank to hide).",
    )
    x_url = models.URLField(
        "X (Twitter) link",
        blank=True,
        help_text="Full link starting with https:// (leave blank to hide).",
    )
    footer_note = models.CharField(
        "Footer note",
        max_length=200,
        default="Pre-owned luxury fashion in India.",
        help_text="Short line shown at the bottom of the footer.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Website settings"
        verbose_name_plural = "Website settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        """Return the single settings record, creating default values if needed."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self) -> str:
        return self.site_name


class HomeBanner(models.Model):
    """Hero banner shown at the top of the home page."""

    label = models.CharField(
        "Small label",
        max_length=80,
        blank=True,
        help_text="Short text shown above the main heading, like 'Pre-Owned Luxury'.",
    )
    title = models.CharField(
        "Main heading",
        max_length=160,
        help_text="Keep it short and clear.",
    )
    subtitle = models.TextField(
        "Short description",
        blank=True,
        help_text="One or two short sentences under the heading.",
    )
    image = models.ImageField(
        "Banner photo",
        upload_to="products/banners/",
        blank=True,
        null=True,
        validators=[validate_image_upload],
        help_text="JPG, PNG, or WEBP, max 5 MB. Best shape is upright (portrait).",
    )
    primary_button_text = models.CharField(
        "Main button text",
        max_length=40,
        default="View Products",
        help_text="Example: View Products",
    )
    primary_button_url = models.CharField(
        "Main button link",
        max_length=200,
        default="/catalog/",
        help_text="Use a path like /catalog/ or a full https:// link.",
    )
    secondary_button_text = models.CharField(
        "Second button text",
        max_length=40,
        blank=True,
        help_text="Leave blank to hide the second button.",
    )
    secondary_button_url = models.CharField(
        "Second button link",
        max_length=200,
        blank=True,
        help_text="Example: /contact/",
    )
    sort_order = models.PositiveIntegerField(
        "Order",
        default=0,
        help_text="Lower numbers appear first.",
    )
    is_active = models.BooleanField(
        "Show on site",
        default=True,
        help_text="Uncheck to hide this banner without deleting it.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "id")
        verbose_name = "Home banner"
        verbose_name_plural = "Home banners"

    def __str__(self) -> str:
        return self.title


class HowItWorksStep(models.Model):
    """Step shown in the 'How it works' section on the home page."""

    step_number = models.PositiveSmallIntegerField(
        "Step number",
        default=1,
        help_text="Controls the number and order (1, 2, 3...).",
    )
    title = models.CharField(
        "Title",
        max_length=100,
        help_text="Short action name, like 'Send Photos'.",
    )
    description = models.TextField(
        "Description",
        help_text="Explain this step in one or two easy sentences.",
    )
    is_active = models.BooleanField(
        "Show on site",
        default=True,
        help_text="Uncheck to hide this step from the home page.",
    )

    class Meta:
        ordering = ("step_number", "id")
        verbose_name = "How it works step"
        verbose_name_plural = "How it works steps"

    def __str__(self) -> str:
        return f"Step {self.step_number}: {self.title}"


class TrustPoint(models.Model):
    """Short promise or trust point shown on the home page."""

    title = models.CharField(
        "Title",
        max_length=100,
        help_text="Short heading, like 'Careful Checks'.",
    )
    description = models.TextField(
        "Description",
        help_text="One short sentence explaining why buyers can trust you.",
    )
    sort_order = models.PositiveIntegerField(
        "Order",
        default=0,
        help_text="Lower numbers appear first.",
    )
    is_active = models.BooleanField(
        "Show on site",
        default=True,
        help_text="Uncheck to hide this point.",
    )

    class Meta:
        ordering = ("sort_order", "id")
        verbose_name = "Trust point"
        verbose_name_plural = "Trust points"

    def __str__(self) -> str:
        return self.title


class FAQ(models.Model):
    """Frequently asked question shown on the home page."""

    question = models.CharField(
        "Question",
        max_length=200,
        help_text="Write the question the way a customer would ask it.",
    )
    answer = models.TextField(
        "Answer",
        help_text="Write a short, clear answer.",
    )
    sort_order = models.PositiveIntegerField(
        "Order",
        default=0,
        help_text="Lower numbers appear first.",
    )
    is_active = models.BooleanField(
        "Show on site",
        default=True,
        help_text="Uncheck to hide this question.",
    )

    class Meta:
        ordering = ("sort_order", "id")
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self) -> str:
        return self.question


import secrets


def generate_message_ref() -> str:
    return f"MSG-{secrets.token_hex(4).upper()}"


class ContactMessage(models.Model):
    """Message sent by a visitor using the Contact page."""

    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_PROGRESS = "in_progress", "In Progress"
        REPLIED = "replied", "Replied"
        CLOSED = "closed", "Closed"

    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contact_messages",
        help_text="Only linked when sent by a logged-in user (never linked just by email).",
    )
    reference_number = models.CharField(
        "Reference number",
        max_length=24,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )
    name = models.CharField("Full name", max_length=120)
    email = models.EmailField("Email address")
    phone = models.CharField(
        "Mobile number",
        max_length=16,
        blank=True,
        validators=[validate_indian_phone_number],
        help_text="Optional 10-digit Indian mobile number.",
    )
    subject = models.CharField("Topic", max_length=160)
    message = models.TextField("Message")
    status = models.CharField(
        "Status",
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True,
    )
    admin_reply = models.TextField("Admin reply", blank=True)
    replied_at = models.DateTimeField("Replied on", null=True, blank=True)
    is_read = models.BooleanField(
        "Read",
        default=False,
        help_text="Check this box after you read or reply to the message.",
    )
    created_at = models.DateTimeField("Sent on", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Contact message"
        verbose_name_plural = "Contact messages"

    def save(self, *args, **kwargs):
        if not self.reference_number:
            self.reference_number = generate_message_ref()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.reference_number}: {self.subject} — {self.name}"


class ContactMessageStatusHistory(models.Model):
    """Logs who changed a contact message's status and when."""

    contact_message = models.ForeignKey(
        ContactMessage,
        on_delete=models.CASCADE,
        related_name="history",
    )
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    note = models.TextField(blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-changed_at", "-id")
        verbose_name = "Message status history"
        verbose_name_plural = "Message status history"

    def __str__(self) -> str:
        return f"{self.contact_message.reference_number}: {self.old_status} → {self.new_status}"


class ChatConversation(models.Model):
    """Support chat thread between one logged-in user and admin staff."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="chat_conversations",
    )
    subject = models.CharField("Topic", max_length=160, default="General help")
    status = models.CharField(
        "Status",
        max_length=10,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "Chat conversation"
        verbose_name_plural = "Chat conversations"

    @property
    def unread_for_user(self) -> int:
        return self.messages.filter(is_staff_reply=True, is_read=False).count()

    @property
    def unread_for_staff(self) -> int:
        return self.messages.filter(is_staff_reply=False, is_read=False).count()

    def __str__(self) -> str:
        return f"{self.subject} — {self.user.email} ({self.get_status_display()})"


class ChatMessage(models.Model):
    """Single message inside a ChatConversation (saved in DB so it survives refresh)."""

    conversation = models.ForeignKey(
        ChatConversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    text = models.TextField("Message")
    is_staff_reply = models.BooleanField(default=False)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        verbose_name = "Chat message"
        verbose_name_plural = "Chat messages"

    def __str__(self) -> str:
        role = "Staff" if self.is_staff_reply else "User"
        return f"[{role}] {self.text[:40]}"
