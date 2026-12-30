import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
import pytest
from django.conf import settings
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.admissions.models import AdmissionApplication
from apps.examinations.models import Exam, ExamMark, ExamResult, ExamSchedule
from apps.examinations.services import compute_exam_results
from apps.fees.models import StudentFee
from apps.library.models import Book, BookIssue
from apps.payments.models import PaymentTransaction
from apps.students.models import Student


@pytest.mark.django_db
def test_all_dashboards_and_exports(client):
    call_command("seed_school_erp")
    role_dashboards = [
        ("superadmin@aureliaacademy.edu", "reports:admin_dashboard"),
        ("principal@aureliaacademy.edu", "reports:principal_dashboard"),
        ("teacher1@aureliaacademy.edu", "reports:teacher_dashboard"),
        ("accountant@aureliaacademy.edu", "reports:accountant_dashboard"),
        ("hr@aureliaacademy.edu", "reports:hr_dashboard"),
        ("parent1@aureliaacademy.edu", "reports:parent_dashboard"),
        ("student1@aureliaacademy.edu", "reports:student_dashboard"),
    ]
    for email, url_name in role_dashboards:
        user = User.objects.get(email=email)
        client.force_login(user)
        resp = client.get(reverse(url_name))
        assert resp.status_code == 200, f"Dashboard {url_name} failed for {email}"

    # Excel export check
    client.force_login(User.objects.get(email="accountant@aureliaacademy.edu"))
    excel_resp = client.get(reverse("reports:export_financial_excel"))
    assert excel_resp.status_code == 200
    assert "spreadsheetml" in excel_resp["Content-Type"]


@pytest.mark.django_db
def test_admission_enrollment_workflow(client):
    call_command("seed_school_erp")
    admin = User.objects.get(email="admin@aureliaacademy.edu")
    client.force_login(admin)
    app_obj = AdmissionApplication.objects.first()
    resp = client.post(reverse("admissions:enroll_application", args=[app_obj.pk]))
    assert resp.status_code == 302
    app_obj.refresh_from_db()
    assert app_obj.status == AdmissionApplication.Status.ENROLLED
    assert app_obj.enrolled_student is not None


@pytest.mark.django_db
def test_razorpay_signature_verification_and_webhook(client):
    call_command("seed_school_erp")
    parent = User.objects.get(email="parent1@aureliaacademy.edu")
    client.force_login(parent)

    pending_fee = StudentFee.objects.filter(status=StudentFee.Status.PENDING).first()
    resp = client.get(reverse("payments:pay_fee", args=[pending_fee.pk]))
    assert resp.status_code == 200

    txn = PaymentTransaction.objects.filter(student_fee=pending_fee).latest("created_at")
    payment_id = "pay_verified_12345"
    sig = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{txn.razorpay_order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    verify_resp = client.post(
        reverse("payments:verify_payment"),
        {
            "razorpay_order_id": txn.razorpay_order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": sig,
        },
    )
    assert verify_resp.status_code == 302
    txn.refresh_from_db()
    pending_fee.refresh_from_db()
    assert txn.status == PaymentTransaction.Status.SUCCESS
    assert pending_fee.status == StudentFee.Status.PAID

    # Webhook rejects invalid signature
    bad_wh = client.post(
        reverse("payments:razorpay_webhook"),
        data=json.dumps({"event": "payment.captured"}),
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE="invalid_sig",
    )
    assert bad_wh.status_code == 403


@pytest.mark.django_db
def test_exam_calculation_and_report_card_pdf(client):
    call_command("seed_school_erp")
    exam = Exam.objects.first()
    schedule = ExamSchedule.objects.filter(exam=exam).first()
    student = Student.objects.first()
    ExamMark.objects.update_or_create(
        schedule=schedule,
        student=student,
        defaults={"theory_marks": Decimal("65.00"), "practical_marks": Decimal("18.00"), "internal_marks": Decimal("9.00")},
    )
    count = compute_exam_results(exam)
    assert count >= 1
    res = ExamResult.objects.get(exam=exam, student=student)
    assert res.percentage == Decimal("92.00")
    assert res.grade == "A+"

    client.force_login(student.user)
    pdf_resp = client.get(reverse("examinations:report_card_pdf", args=[exam.pk, student.pk]))
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"


@pytest.mark.django_db
def test_library_overdue_fine_and_api_jwt(client):
    call_command("seed_school_erp")
    book = Book.objects.first()
    student_user = User.objects.get(email="student1@aureliaacademy.edu")
    issue = BookIssue.objects.create(
        book=book,
        borrower=student_user,
        due_date=timezone.localdate() - timedelta(days=4),
    )
    assert issue.calculate_fine() == Decimal("20.00")

    # Test DRF API + JWT
    token_resp = client.post(
        reverse("token_obtain_pair"),
        {"email": "superadmin@aureliaacademy.edu", "password": "SchoolERP@2026!"},
    )
    assert token_resp.status_code == 200
    access = token_resp.json()["access"]
    api_resp = client.get("/api/v1/students/", HTTP_AUTHORIZATION=f"Bearer {access}")
    assert api_resp.status_code == 200
