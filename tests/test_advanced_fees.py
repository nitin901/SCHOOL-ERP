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
from apps.academics.models import AcademicSession, SchoolClass
from apps.fees.models import (
    FeeAuditLog,
    FeeHead,
    FeeStructure,
    FeeStructureItem,
    LateFeeRule,
    Scholarship,
    StudentDiscount,
    StudentFeeCharge,
    StudentFeeLedger,
)
from apps.fees.services import (
    adjust_student_ledger,
    allocate_fee_structure_to_student,
    apply_late_fees_for_ledger,
    approve_scholarship,
    approve_student_discount,
    copy_fee_structure_to_session,
    generate_installments_for_structure,
    waive_late_fee,
)
from apps.payments.models import FeePayment, FeeReceipt, PaymentWebhookEvent
from apps.payments.services import confirm_fee_payment, process_fee_refund
from apps.students.models import Student


@pytest.mark.django_db
def test_fee_structure_creation_modification_copy_and_head_delete_protection(client):
    call_command("seed_school_erp")
    accountant = User.objects.get(email="accountant@aureliaacademy.edu")
    client.force_login(accountant)

    # Create unused fee head and delete it -> allowed
    unused = FeeHead.objects.create(name="Robotics Fee", code="ROB", head_type=FeeHead.HeadType.ACTIVITY)
    del_resp = client.post(reverse("fees:fee_head_delete", args=[unused.pk]))
    assert del_resp.status_code == 302
    assert not FeeHead.objects.filter(pk=unused.pk).exists()

    # Used fee head cannot be deleted
    used_head = FeeHead.objects.get(code="TUI")
    client.post(reverse("fees:fee_head_delete", args=[used_head.pk]))
    assert FeeHead.objects.filter(pk=used_head.pk).exists()

    # Create & modify class-wise fee structure for Nursery
    nursery = SchoolClass.objects.get(name="Nursery")
    session = AcademicSession.objects.get(is_current=True)
    struct = FeeStructure.objects.create(
        session=session,
        school_class=nursery,
        name="Nursery Annual Plan",
        frequency=FeeStructure.Frequency.QUARTERLY,
    )
    FeeStructureItem.objects.create(fee_structure=struct, fee_head=used_head, amount=Decimal("40000.00"))
    struct.recalculate_total()
    assert struct.amount == Decimal("40000.00")

    installments = generate_installments_for_structure(struct)
    assert len(installments) == 4
    assert sum(i.amount for i in installments) == Decimal("40000.00")

    # Copy to next academic session as DRAFT
    next_session = AcademicSession.objects.create(
        name="2027-2028",
        start_date=session.start_date + timedelta(days=365),
        end_date=session.end_date + timedelta(days=365),
    )
    copied = copy_fee_structure_to_session(struct, next_session, user=accountant)
    assert copied.status == FeeStructure.Status.DRAFT
    assert copied.is_published is False
    assert copied.items.count() == 1
    assert copied.installments.count() == 4


@pytest.mark.django_db
def test_allocation_snapshot_partial_full_overpayment_and_receipt(client):
    call_command("seed_school_erp")
    accountant = User.objects.get(email="accountant@aureliaacademy.edu")
    session = AcademicSession.objects.get(is_current=True)
    student2 = Student.objects.get(admission_number="AIA-2026-0002")
    struct = FeeStructure.objects.filter(school_class=student2.current_class, is_published=True).first()

    ledger = allocate_fee_structure_to_student(student2, struct, user=accountant)
    initial_total = ledger.total_assigned
    assert ledger.allocation.structure_snapshot["items"]
    assert ledger.outstanding_amount == initial_total

    # Partial payment
    p1 = FeePayment.objects.create(
        student=student2,
        ledger=ledger,
        amount=Decimal("10000.00"),
        payment_method=FeePayment.Method.UPI,
        idempotency_key="idem-partial-1",
    )
    r1 = confirm_fee_payment(p1.pk, collected_by=accountant)
    ledger.refresh_from_db()
    assert r1.previous_balance == initial_total
    assert r1.remaining_balance == initial_total - Decimal("10000.00")
    assert ledger.outstanding_amount == initial_total - Decimal("10000.00")

    # Duplicate confirmation is idempotent
    r1_dup = confirm_fee_payment(p1.pk, collected_by=accountant)
    assert r1_dup.pk == r1.pk

    # Duplicate HTTP submission with same idempotency_key prevented
    client.force_login(accountant)
    dup_resp = client.post(
        reverse("payments:pay_ledger", args=[ledger.pk]),
        {"amount": "10000.00", "payment_method": "UPI", "idempotency_key": "idem-partial-1"},
    )
    assert dup_resp.status_code == 302
    assert FeePayment.objects.filter(idempotency_key="idem-partial-1").count() == 1

    # Full payment + overpayment credit
    rem = ledger.outstanding_amount
    p2 = FeePayment.objects.create(
        student=student2,
        ledger=ledger,
        amount=rem + Decimal("500.00"),
        payment_method=FeePayment.Method.CASH,
    )
    confirm_fee_payment(p2.pk, collected_by=accountant)
    ledger.refresh_from_db()
    assert ledger.outstanding_amount == Decimal("0.00")
    assert ledger.credit_balance == Decimal("500.00")

    # Receipt PDF check
    pdf_resp = client.get(reverse("payments:fee_receipt_pdf", args=[r1.pk]))
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"


@pytest.mark.django_db
def test_late_fee_calculation_no_double_apply_and_waiver():
    call_command("seed_school_erp")
    accountant = User.objects.get(email="accountant@aureliaacademy.edu")
    student2 = Student.objects.get(admission_number="AIA-2026-0002")
    struct = FeeStructure.objects.filter(school_class=student2.current_class, is_published=True).first()
    ledger = allocate_fee_structure_to_student(student2, struct, user=accountant)

    # Make first charge overdue by 10 days (grace=5, daily=50 => 5 * 50 = 250)
    ch = ledger.charges.first()
    ch.due_date = timezone.localdate() - timedelta(days=10)
    ch.save(update_fields=["due_date"])

    applied_count = apply_late_fees_for_ledger(ledger)
    assert applied_count >= 1
    ch.refresh_from_db()
    assert ch.late_fee_amount == Decimal("250.00")
    assert ch.late_fee_applied is True

    # Running again must NOT apply late fee twice
    assert apply_late_fees_for_ledger(ledger) == 0

    # Waive late fee with mandatory reason
    ledger.refresh_from_db()
    total_before_waiver = ledger.total_late_fee
    waive_late_fee(ch, accountant, "Parent medical emergency")
    ch.refresh_from_db()
    ledger.refresh_from_db()
    assert ch.late_fee_waived is True
    assert ledger.total_late_fee == total_before_waiver - Decimal("250.00")


@pytest.mark.django_db
def test_discount_scholarship_refund_and_ledger_adjustment():
    call_command("seed_school_erp")
    principal = User.objects.get(email="principal@aureliaacademy.edu")
    accountant = User.objects.get(email="accountant@aureliaacademy.edu")
    student3 = Student.objects.get(admission_number="AIA-2026-0003")
    session = AcademicSession.objects.get(is_current=True)
    struct = FeeStructure.objects.filter(school_class=student3.current_class, is_published=True).first()
    ledger = allocate_fee_structure_to_student(student3, struct, user=accountant)

    # Discount approval
    disc = StudentDiscount.objects.create(
        student=student3, session=session, category=StudentDiscount.Category.SIBLING,
        discount_type="FIXED", value=Decimal("5000.00"), reason="Sibling in Grade 5",
    )
    approve_student_discount(disc, principal)
    ledger.refresh_from_db()
    assert ledger.total_discount == Decimal("5000.00")

    # Scholarship approval
    sch = Scholarship.objects.create(
        name="STEM Excellence", code="STEM-2026", student=student3, session=session,
        is_percentage=False, value=Decimal("3000.00"),
    )
    approve_scholarship(sch, principal)
    ledger.refresh_from_db()
    assert ledger.total_discount == Decimal("8000.00")

    # Manual adjustment
    adjust_student_ledger(ledger, Decimal("1000.00"), accountant, "Library credit adjustment")
    ledger.refresh_from_db()
    assert ledger.total_adjusted == Decimal("1000.00")

    # Payment & Refund
    pay = FeePayment.objects.create(student=student3, ledger=ledger, amount=Decimal("10000.00"), payment_method=FeePayment.Method.CASH)
    confirm_fee_payment(pay.pk, collected_by=accountant)
    refund = process_fee_refund(pay, Decimal("2000.00"), "Excess deposit refunded", accountant)
    ledger.refresh_from_db()
    assert refund.amount == Decimal("2000.00")
    assert ledger.total_refunded == Decimal("2000.00")
    assert FeeAuditLog.objects.filter(student=student3, action="FEE_REFUND").exists()


@pytest.mark.django_db
def test_failed_payment_webhook_and_role_permissions(client):
    call_command("seed_school_erp")
    student1 = Student.objects.get(admission_number="AIA-2026-0001")
    ledger = StudentFeeLedger.objects.filter(student=student1).first()

    # Failed payment via webhook
    fp = FeePayment.objects.create(
        student=student1, ledger=ledger, amount=Decimal("5000.00"),
        payment_method=FeePayment.Method.RAZORPAY, gateway_order_id="order_fail_999",
    )
    payload_fail = json.dumps({"event": "payment.failed", "created_at": 1700000001, "payload": {"payment": {"entity": {"order_id": "order_fail_999", "id": "pay_fail_1", "error_description": "Insufficient funds"}}}}).encode()
    sig_fail = hmac.new(settings.RAZORPAY_WEBHOOK_SECRET.encode(), payload_fail, hashlib.sha256).hexdigest()
    wh_resp = client.post(
        reverse("payments:razorpay_webhook"),
        data=payload_fail,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig_fail,
        HTTP_X_RAZORPAY_EVENT_ID="evt_fail_999",
    )
    assert wh_resp.status_code == 200
    fp.refresh_from_db()
    assert fp.status == FeePayment.Status.FAILED

    # Successful webhook
    fp_ok = FeePayment.objects.create(
        student=student1, ledger=ledger, amount=Decimal("5000.00"),
        payment_method=FeePayment.Method.RAZORPAY, gateway_order_id="order_ok_888",
    )
    payload_ok = json.dumps({"event": "payment.captured", "created_at": 1700000002, "payload": {"payment": {"entity": {"order_id": "order_ok_888", "id": "pay_ok_888"}}}}).encode()
    sig_ok = hmac.new(settings.RAZORPAY_WEBHOOK_SECRET.encode(), payload_ok, hashlib.sha256).hexdigest()
    wh_ok = client.post(
        reverse("payments:razorpay_webhook"),
        data=payload_ok,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig_ok,
        HTTP_X_RAZORPAY_EVENT_ID="evt_ok_888",
    )
    assert wh_ok.status_code == 200
    fp_ok.refresh_from_db()
    assert fp_ok.status == FeePayment.Status.SUCCESS
    assert FeeReceipt.objects.filter(payment=fp_ok).exists()
    assert PaymentWebhookEvent.objects.filter(event_id="evt_ok_888", processed=True).exists()

    # Role permissions: Parent can view own child's ledger, but NOT Accountant views or another student's ledger
    parent1 = User.objects.get(email="parent1@aureliaacademy.edu")
    client.force_login(parent1)
    assert client.get(reverse("fees:student_ledger_detail", args=[ledger.pk])).status_code == 200
    assert client.get(reverse("fees:fee_structure_list")).status_code == 403
    assert client.get(reverse("fees:defaulter_dashboard")).status_code == 403

    # Accountant can access defaulters & 15 reports
    accountant = User.objects.get(email="accountant@aureliaacademy.edu")
    client.force_login(accountant)
    assert client.get(reverse("fees:defaulter_dashboard")).status_code == 200
    assert client.get(reverse("fees:fee_reports_hub")).status_code == 200
    assert client.get(reverse("fees:fee_reports_hub") + "?export=excel").status_code == 200
    assert client.get(reverse("fees:fee_reports_hub") + "?export=pdf").status_code == 200
