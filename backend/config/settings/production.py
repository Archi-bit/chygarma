import os

from django.core.exceptions import ImproperlyConfigured

from .base import *

if SECRET_KEY.startswith("django-insecure-") or len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY to a random value of at least 50 characters.")
if not os.getenv("DJANGO_ALLOWED_HOSTS") or os.getenv("POSTGRES_PASSWORD", "") in {"", "change-this-local-password"}:
    raise ImproperlyConfigured("Set DJANGO_ALLOWED_HOSTS and POSTGRES_PASSWORD.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SECURE_HSTS_SECONDS = 3600
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
