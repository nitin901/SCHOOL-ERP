"""Test settings (fast SQLite in-memory, MD5 password hasher for speed, LocMemCache)."""
from .base import *  # noqa: F403, F401

DEBUG = False
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "test-cache",
    }
}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
