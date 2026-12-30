from django.utils import timezone
from apps.core.utils import get_client_ip
from .models import UserSession


class SecurityHeadersAndSessionMiddleware:
    """
    1. Prevents public/browser caching on authenticated ERP routes (/erp/, /api/, /admin/).
    2. Tracks active user session metadata.
    3. Adds defense-in-depth security headers.
    """

    PRIVATE_PREFIXES = ("/erp/", "/accounts/", "/api/", "/admin/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Never cache private ERP or authenticated responses
        if request.path.startswith(self.PRIVATE_PREFIXES) or (
            hasattr(request, "user") and request.user.is_authenticated
        ):
            response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0, private"
            response["Pragma"] = "no-cache"

        # Defense-in-depth headers
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("X-Frame-Options", "DENY")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")

        # Update session tracking for authenticated users
        if hasattr(request, "user") and request.user.is_authenticated and request.session.session_key:
            UserSession.objects.update_or_create(
                session_key=request.session.session_key,
                defaults={
                    "user": request.user,
                    "ip_address": get_client_ip(request),
                    "user_agent": request.META.get("HTTP_USER_AGENT", "")[:512],
                    "last_activity": timezone.now(),
                },
            )

        return response
