from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from .forms import LoginForm, ProfileUpdateForm, UserCreateForm, UserUpdateForm
from .models import ADMIN_ROLES, LoginHistory, User, UserRole, UserSession
from .services import authenticate_with_security, send_verification_email, verify_email_token
from .totp import generate_totp_secret, get_provisioning_uri, verify_totp_code


def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard_redirect")

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user, error = authenticate_with_security(
            request,
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            totp_code=form.cleaned_data.get("totp_code", ""),
        )
        if user:
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name()}!")
            next_url = request.GET.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect("accounts:dashboard_redirect")
        messages.error(request, error)

    return render(request, "accounts/login.html", {"form": form})


@login_required
@require_POST
def logout_view(request):
    session_key = request.session.session_key
    log_audit_event(
        action=AuditLog.Action.LOGOUT,
        module="accounts",
        description=f"User {request.user.email} logged out.",
        user=request.user,
        request=request,
    )
    if session_key:
        UserSession.objects.filter(session_key=session_key).delete()
    logout(request)
    messages.info(request, "You have been signed out securely.")
    return redirect("accounts:login")


@login_required
def dashboard_redirect(request):
    """Route authenticated users to their role-specific dashboard."""
    role = request.user.role
    mapping = {
        UserRole.SUPER_ADMIN: "reports:admin_dashboard",
        UserRole.SCHOOL_ADMIN: "reports:admin_dashboard",
        UserRole.PRINCIPAL: "reports:principal_dashboard",
        UserRole.VICE_PRINCIPAL: "reports:principal_dashboard",
        UserRole.TEACHER: "reports:teacher_dashboard",
        UserRole.ACCOUNTANT: "reports:accountant_dashboard",
        UserRole.HR_MANAGER: "reports:hr_dashboard",
        UserRole.PARENT: "reports:parent_dashboard",
        UserRole.STUDENT: "reports:student_dashboard",
        UserRole.LIBRARIAN: "library:book_list",
        UserRole.TRANSPORT_MANAGER: "transport:vehicle_list",
        UserRole.EXAM_CONTROLLER: "examinations:exam_list",
    }
    return redirect(mapping.get(role, "reports:admin_dashboard"))


@login_required
def profile_view(request):
    form = ProfileUpdateForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated successfully.")
        return redirect("accounts:profile")

    sessions = UserSession.objects.filter(user=request.user)[:10]
    history = LoginHistory.objects.filter(user=request.user)[:10]
    totp_uri = ""
    if not request.user.is_2fa_enabled:
        if not request.user.totp_secret:
            request.user.totp_secret = generate_totp_secret()
            request.user.save(update_fields=["totp_secret"])
        totp_uri = get_provisioning_uri(request.user.totp_secret, request.user.email)

    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "sessions": sessions,
            "login_history": history,
            "totp_uri": totp_uri,
        },
    )


@login_required
@require_POST
def toggle_2fa_view(request):
    action = request.POST.get("action")
    if action == "enable":
        code = request.POST.get("totp_code", "").strip()
        if verify_totp_code(request.user.totp_secret, code):
            request.user.is_2fa_enabled = True
            request.user.save(update_fields=["is_2fa_enabled"])
            messages.success(request, "Two-factor authentication enabled.")
        else:
            messages.error(request, "Invalid 6-digit authenticator code.")
    elif action == "disable":
        request.user.is_2fa_enabled = False
        request.user.totp_secret = ""
        request.user.save(update_fields=["is_2fa_enabled", "totp_secret"])
        messages.info(request, "Two-factor authentication disabled.")
    return redirect("accounts:profile")


def verify_email_view(request, token):
    user = verify_email_token(token)
    if user:
        messages.success(request, "Email verified successfully! You can now sign in.")
    else:
        messages.error(request, "Verification link is invalid or expired.")
    return redirect("accounts:login")


def _require_admin(user):
    if not (user.is_superuser or user.role in ADMIN_ROLES):
        raise PermissionDenied("Administrator privileges required.")


@login_required
def user_list_view(request):
    _require_admin(request.user)
    role_filter = request.GET.get("role", "")
    qs = User.objects.all()
    if role_filter:
        qs = qs.filter(role=role_filter)
    return render(
        request,
        "accounts/user_list.html",
        {"users": qs[:200], "roles": UserRole.choices, "role_filter": role_filter},
    )


@login_required
def user_create_view(request):
    _require_admin(request.user)
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        if not user.is_email_verified:
            send_verification_email(request, user)
        log_audit_event(
            action=AuditLog.Action.CREATE,
            module="accounts",
            description=f"Created user {user.email} with role {user.role}",
            object_id=str(user.pk),
            request=request,
        )
        messages.success(request, f"User {user.email} created.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": "Create User"})


@login_required
def user_edit_view(request, pk):
    _require_admin(request.user)
    target = get_object_or_404(User, pk=pk)
    form = UserUpdateForm(request.POST or None, instance=target)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            module="accounts",
            description=f"Updated user {target.email} (role={target.role}, active={target.is_active})",
            object_id=str(target.pk),
            request=request,
        )
        messages.success(request, f"User {target.email} updated.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": f"Edit {target.email}", "target": target})


@login_required
@require_POST
def user_unlock_view(request, pk):
    _require_admin(request.user)
    target = get_object_or_404(User, pk=pk)
    target.reset_lockout()
    messages.success(request, f"Account {target.email} unlocked.")
    return redirect("accounts:user_list")


@login_required
def login_history_view(request):
    _require_admin(request.user)
    logs = LoginHistory.objects.select_related("user")[:200]
    return render(request, "accounts/login_history.html", {"logs": logs})
