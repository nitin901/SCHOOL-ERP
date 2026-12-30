import secrets
import string
from django.utils import timezone


def get_client_ip(request) -> str:
    """Extract real client IP respecting Cloudflare CF-Connecting-IP and X-Forwarded-For."""
    cf_ip = request.META.get("HTTP_CF_CONNECTING_IP")
    if cf_ip:
        return cf_ip.strip()
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


def generate_code(prefix: str, year: int | None = None, length: int = 5) -> str:
    """Generate a readable unique reference code like ADM-2026-48291."""
    yr = year or timezone.now().year
    digits = "".join(secrets.choice(string.digits) for _ in range(length))
    return f"{prefix}-{yr}-{digits}"
