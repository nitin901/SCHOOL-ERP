import pytest
from django.urls import reverse
from apps.accounts.models import LoginHistory, User, UserRole
from apps.accounts.totp import generate_totp_secret, get_totp_code, verify_totp_code


@pytest.mark.django_db
def test_login_lockout_after_five_failures(client):
    user = User.objects.create_user(
        email="locktest@aureliaacademy.edu",
        password="StrongPassword@2026!",
        first_name="Lock",
        role=UserRole.TEACHER,
    )
    login_url = reverse("accounts:login")
    for _ in range(5):
        client.post(login_url, {"email": user.email, "password": "WrongPassword!"})

    user.refresh_from_db()
    assert user.is_locked is True
    assert LoginHistory.objects.filter(email_attempted=user.email, success=False).count() == 5

    # Even with correct password, locked account is rejected
    resp = client.post(login_url, {"email": user.email, "password": "StrongPassword@2026!"})
    assert resp.status_code == 200
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_totp_2fa_verification():
    secret = generate_totp_secret()
    code = get_totp_code(secret)
    assert verify_totp_code(secret, code) is True
    assert verify_totp_code(secret, "000000") is False


@pytest.mark.django_db
def test_rbac_blocks_student_from_admin_dashboard(client):
    student = User.objects.create_user(
        email="stud_rbac@aureliaacademy.edu",
        password="StrongPassword@2026!",
        first_name="Stud",
        role=UserRole.STUDENT,
    )
    client.force_login(student)
    resp = client.get(reverse("reports:admin_dashboard"))
    assert resp.status_code == 403


@pytest.mark.django_db
def test_private_erp_routes_set_no_cache_headers(client):
    admin = User.objects.create_user(
        email="admin_cache@aureliaacademy.edu",
        password="StrongPassword@2026!",
        first_name="Admin",
        role=UserRole.SUPER_ADMIN,
        is_staff=True,
    )
    client.force_login(admin)
    resp = client.get(reverse("reports:admin_dashboard"))
    assert resp.status_code == 200
    assert "no-store" in resp["Cache-Control"]
    assert resp["X-Frame-Options"] == "DENY"
