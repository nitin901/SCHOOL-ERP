from apps.core.utils import get_client_ip
from .middleware import get_current_request
from .models import AuditLog


def log_audit_event(
    *,
    action: str,
    module: str,
    description: str,
    user=None,
    object_id: str = "",
    metadata: dict | None = None,
    request=None,
):
    """Record an audit log entry without exposing secrets or passwords."""
    req = request or get_current_request()
    ip_addr = get_client_ip(req) if req else None
    ua = req.META.get("HTTP_USER_AGENT", "")[:512] if req else ""
    actor = user or (req.user if req and getattr(req, "user", None) and req.user.is_authenticated else None)

    # Scrub any sensitive keys from metadata
    safe_meta = {}
    if metadata:
        blocked = {"password", "secret", "token", "csrfmiddlewaretoken", "totp_secret"}
        safe_meta = {k: v for k, v in metadata.items() if k.lower() not in blocked}

    return AuditLog.objects.create(
        user=actor,
        action=action,
        module=module,
        object_id=str(object_id),
        description=description,
        ip_address=ip_addr,
        user_agent=ua,
        metadata=safe_meta,
    )
