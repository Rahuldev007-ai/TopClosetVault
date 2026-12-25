"""Merge a guest shopping cart into the user's cart upon login."""
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .utils import merge_session_cart_into_user_cart


@receiver(user_logged_in)
def on_user_login_merge_cart(sender, request, user, **kwargs):
    session_key = request.session.get("pre_login_session_key") or request.session.session_key
    merge_session_cart_into_user_cart(session_key, user)
