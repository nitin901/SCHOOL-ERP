"""Development settings."""
from .base import *  # noqa: F403, F401

DEBUG = True
ALLOWED_HOSTS = ["*"]
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "https://*.app.github.dev",
    "https://*.githubpreview.dev",
    "https://*.trycloudflare.com",
]
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
