from django.contrib.auth import authenticate
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.core.mail import send_mail
from django.conf import settings
from django.urls import reverse
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.core.utils import get_client_ip
from .models import LoginHistory, User
from .totp import verify_totp_code

EMAIL_SIGNER = TimestampSigner(salt="email-verification")


def record_login_attempt(request, email: str, user=None, success: bool = False, reason: str = ""):
    ip = get_client_ip(request)
    ua = request.META.get("HTTP_USER_AGENT", "")[:512]
    LoginHistory.objects.create(
        user=user,
        email_attempted=email,
        ip_address=ip,
        user_agent=ua,
        success=success,
        failure_reason=reason[:255],
    )
    log_audit_event(
        action=AuditLog.Action.LOGIN if success else AuditLog.Action.LOGIN_FAILED,
        module="accounts",
        description=f"Login {'succeeded' if success else 'failed'} for {email}" + (f": {reason}" if reason else ""),
        user=user,
        object_id=str(user.pk) if user else "",
        request=request,
    )


def authenticate_with_security(request, email: str, password: str, totp_code: str = ""):
    """Authenticate user enforcing lockout, activation, and optional 2FA."""
    email_norm = email.strip().lower()
    user_obj = User.objects.filter(email__iexact=email_norm).first()

    if user_obj and user_obj.is_locked:
        record_login_attempt(request, email_norm, user=user_obj, success=False, reason="Account locked")
        return None, "Account is temporarily locked due to multiple failed login attempts. Try again later."

    user = authenticate(request, username=email_norm, password=password)
    if user is None:
        if user_obj:
            user_obj.register_failed_login()
        record_login_attempt(request, email_norm, user=user_obj, success=False, reason="Invalid credentials")
        return None, "Invalid email or password."

    if not user.is_active:
        record_login_attempt(request, email_norm, user=user, success=False, reason="Account inactive")
        return None, "Your account is deactivated. Please contact the school administrator."

    if user.is_2fa_enabled:
        if not totp_code:
            return None, "Two-factor authentication code is required."
        if not verify_totp_code(user.totp_secret, totp_code):
            user.register_failed_login()
            record_login_attempt(request, email_norm, user=user, success=False, reason="Invalid 2FA code")
            return None, "Invalid 2FA verification code."

    ip = get_client_ip(request)
    user.reset_lockout(ip_address=ip)
    record_login_attempt(request, email_norm, user=user, success=True)
    return user, ""


def send_verification_email(request, user: User):
    token = EMAIL_SIGNER.sign(str(user.pk))
    verify_url = request.build_absolute_uri(reverse("accounts:verify_email", args=[token]))
    send_mail(
        subject=f"Verify your {settings.SCHOOL_NAME} account",
        message=f"Hello {user.get_full_name()},\n\nVerify your email by visiting:\n{verify_url}\n",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True,
    )


def verify_email_token(token: str, max_age: int = 86400) -> User | None:
    try:
        user_id = EMAIL_SIGNER.unsign(token, max_age=max_age)
        user = User.objects.filter(pk=user_id).first()
        if user and not user.is_email_verified:
            user.is_email_verified = True
            user.save(update_fields=["is_email_verified"])
        return user
    except (BadSignature, SignatureExpired):
        return None
