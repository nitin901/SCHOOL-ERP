import json
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from apps.accounts.models import UserRole
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.fees.models import StudentFee, StudentFeeCharge, StudentFeeLedger
from apps.reports.exports import render_simple_pdf
from apps.website_cms.models import SchoolSiteSettings
from .models import FeePayment, FeeReceipt, PaymentTransaction, PaymentWebhookEvent
from .razorpay_service import create_razorpay_order, verify_razorpay_signature, verify_webhook_signature
from .services import confirm_fee_payment, process_fee_refund


def _authorize_fee_access(user, student):
    if user.is_admin_role or user.role == UserRole.ACCOUNTANT:
        return
    if user.role == UserRole.STUDENT and student.user_id == user.id:
        return
    if user.role == UserRole.PARENT and student.parent and student.parent.user_id == user.id:
        return
    raise PermissionDenied("You are not authorized to access this fee record.")


@login_required
def pay_fee(request, fee_id):
    fee = get_object_or_404(StudentFee.objects.select_related("student__user", "fee_structure__category"), pk=fee_id)
    _authorize_fee_access(request.user, fee.student)

    if fee.balance_due <= 0:
        messages.info(request, "This invoice is already paid in full.")
        return redirect("fees:fee_list")

    if request.method == "POST" and (request.user.is_admin_role or request.user.role == UserRole.ACCOUNTANT):
        method = request.POST.get("payment_method", PaymentTransaction.Method.CASH)
        amount = Decimal(request.POST.get("amount", str(fee.balance_due)))
        with transaction.atomic():
            txn = PaymentTransaction.objects.create(
                student_fee=fee,
                amount=amount,
                payment_method=method,
                status=PaymentTransaction.Status.SUCCESS,
                paid_at=timezone.now(),
                collected_by=request.user,
            )
            fee.paid_amount += amount
            fee.save(update_fields=["paid_amount"])
            fee.update_status()
            log_audit_event(
                action=AuditLog.Action.PAYMENT,
                module="payments",
                description=f"Recorded offline payment {txn.receipt_number} of INR {amount}",
                object_id=str(txn.pk),
                request=request,
            )
        messages.success(request, f"Offline payment recorded! Receipt: {txn.receipt_number}")
        return redirect("payments:receipt_pdf", pk=txn.pk)

    txn = PaymentTransaction.objects.create(
        student_fee=fee,
        amount=fee.balance_due,
        payment_method=PaymentTransaction.Method.RAZORPAY,
        status=PaymentTransaction.Status.CREATED,
    )
    order = create_razorpay_order(fee.balance_due, txn.receipt_number)
    txn.razorpay_order_id = order["id"]
    txn.save(update_fields=["razorpay_order_id"])

    return render(
        request,
        "erp/payments/checkout.html",
        {"fee": fee, "txn": txn, "order": order, "razorpay_key_id": settings.RAZORPAY_KEY_ID},
    )


@login_required
@require_POST
@transaction.atomic
def verify_payment(request):
    order_id = request.POST.get("razorpay_order_id", "")
    payment_id = request.POST.get("razorpay_payment_id", "")
    signature = request.POST.get("razorpay_signature", "")

    txn = get_object_or_404(PaymentTransaction, razorpay_order_id=order_id)
    _authorize_fee_access(request.user, txn.student_fee.student)

    if not verify_razorpay_signature(order_id, payment_id, signature):
        txn.status = PaymentTransaction.Status.FAILED
        txn.save(update_fields=["status"])
        messages.error(request, "Payment signature verification failed.")
        return redirect("fees:fee_list")

    if txn.status != PaymentTransaction.Status.SUCCESS:
        txn.razorpay_payment_id = payment_id
        txn.razorpay_signature = signature
        txn.status = PaymentTransaction.Status.SUCCESS
        txn.paid_at = timezone.now()
        txn.save()

        fee = txn.student_fee
        fee.paid_amount += txn.amount
        fee.save(update_fields=["paid_amount"])
        fee.update_status()

    messages.success(request, f"Payment verified! Receipt {txn.receipt_number} generated.")
    return redirect("payments:receipt_pdf", pk=txn.pk)


@login_required
def pay_ledger(request, ledger_id):
    """Enterprise payment checkout for StudentFeeLedger (partial/full, online/offline, idempotent)."""
    ledger = get_object_or_404(StudentFeeLedger.objects.select_related("student__user", "session"), pk=ledger_id)
    _authorize_fee_access(request.user, ledger.student)

    charge_id = request.GET.get("charge") or request.POST.get("charge_id")
    charge = get_object_or_404(StudentFeeCharge, pk=charge_id, ledger=ledger) if charge_id else None
    default_amount = charge.balance_due if charge else ledger.outstanding_amount

    if request.method == "POST":
        amount = Decimal(request.POST.get("amount", "0") or "0")
        method = request.POST.get("payment_method", FeePayment.Method.RAZORPAY)
        idem_key = request.POST.get("idempotency_key", "").strip() or None

        if amount <= Decimal("0.00"):
            messages.error(request, "Payment amount must be greater than zero.")
            return redirect("fees:student_ledger_detail", pk=ledger.pk)

        if idem_key:
            existing = FeePayment.objects.filter(idempotency_key=idem_key).first()
            if existing and hasattr(existing, "receipt"):
                messages.info(request, "Duplicate submission prevented; showing existing receipt.")
                return redirect("payments:fee_receipt_detail", receipt_id=existing.receipt.pk)

        is_staff_offline = method != FeePayment.Method.RAZORPAY
        if is_staff_offline:
            if not (request.user.is_admin_role or request.user.role == UserRole.ACCOUNTANT):
                raise PermissionDenied("Only Accountants or Administrators can record offline payments.")
            payment = FeePayment.objects.create(
                student=ledger.student,
                ledger=ledger,
                charge=charge,
                amount=amount,
                payment_method=method,
                status=FeePayment.Status.INITIATED,
                idempotency_key=idem_key,
                notes=request.POST.get("notes", ""),
            )
            receipt = confirm_fee_payment(payment.pk, collected_by=request.user)
            messages.success(request, f"Payment recorded! Receipt {receipt.receipt_number}")
            return redirect("payments:fee_receipt_detail", receipt_id=receipt.pk)

        # Online Razorpay initiation
        payment = FeePayment.objects.create(
            student=ledger.student,
            ledger=ledger,
            charge=charge,
            amount=amount,
            payment_method=FeePayment.Method.RAZORPAY,
            status=FeePayment.Status.INITIATED,
            idempotency_key=idem_key,
        )
        order = create_razorpay_order(amount, payment.payment_reference)
        payment.gateway_order_id = order["id"]
        payment.save(update_fields=["gateway_order_id"])
        return render(
            request,
            "erp/payments/ledger_checkout.html",
            {
                "ledger": ledger,
                "charge": charge,
                "payment": payment,
                "order": order,
                "razorpay_key_id": settings.RAZORPAY_KEY_ID,
            },
        )

    return render(
        request,
        "erp/payments/ledger_pay_form.html",
        {
            "ledger": ledger,
            "charge": charge,
            "default_amount": default_amount,
            "methods": FeePayment.Method.choices,
        },
    )


@login_required
@require_POST
def verify_ledger_payment(request):
    order_id = request.POST.get("razorpay_order_id", "")
    payment_id = request.POST.get("razorpay_payment_id", "")
    signature = request.POST.get("razorpay_signature", "")

    payment = get_object_or_404(FeePayment, gateway_order_id=order_id)
    _authorize_fee_access(request.user, payment.student)

    if not verify_razorpay_signature(order_id, payment_id, signature):
        payment.status = FeePayment.Status.FAILED
        payment.failure_reason = "Invalid Razorpay signature"
        payment.save(update_fields=["status", "failure_reason"])
        messages.error(request, "Payment signature verification failed.")
        return redirect("fees:student_ledger_detail", pk=payment.ledger_id)

    receipt = confirm_fee_payment(
        payment.pk,
        gateway_payment_id=payment_id,
        gateway_signature=signature,
    )
    messages.success(request, f"Payment verified! Official receipt {receipt.receipt_number} issued.")
    return redirect("payments:fee_receipt_detail", receipt_id=receipt.pk)


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    """Secure, idempotent Razorpay webhook handler verifying X-Razorpay-Signature."""
    sig = request.META.get("HTTP_X_RAZORPAY_SIGNATURE", "")
    if not verify_webhook_signature(request.body, sig):
        return HttpResponseForbidden("Invalid webhook signature")

    payload = json.loads(request.body.decode("utf-8"))
    event_id = request.META.get("HTTP_X_RAZORPAY_EVENT_ID") or f"{payload.get('event')}_{payload.get('created_at', '')}"
    event_type = payload.get("event", "")
    entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = entity.get("order_id", "")
    payment_id = entity.get("id", "")

    wh, created = PaymentWebhookEvent.objects.get_or_create(
        event_id=event_id,
        defaults={
            "event_type": event_type,
            "gateway_order_id": order_id,
            "gateway_payment_id": payment_id,
            "signature_verified": True,
            "payload": payload,
        },
    )
    if wh.processed:
        return JsonResponse({"status": "already_processed"})

    if event_type == "payment.captured" and order_id:
        # Handle enterprise FeePayment
        fp = FeePayment.objects.filter(gateway_order_id=order_id).first()
        if fp:
            confirm_fee_payment(fp.pk, gateway_payment_id=payment_id)
        # Handle legacy PaymentTransaction
        with transaction.atomic():
            txn = PaymentTransaction.objects.filter(razorpay_order_id=order_id).first()
            if txn and txn.status != PaymentTransaction.Status.SUCCESS:
                txn.razorpay_payment_id = payment_id
                txn.status = PaymentTransaction.Status.SUCCESS
                txn.paid_at = timezone.now()
                txn.save()
                fee = txn.student_fee
                if fee:
                    fee.paid_amount += txn.amount
                    fee.save(update_fields=["paid_amount"])
                    fee.update_status()
    elif event_type == "payment.failed" and order_id:
        FeePayment.objects.filter(gateway_order_id=order_id, status=FeePayment.Status.INITIATED).update(
            status=FeePayment.Status.FAILED,
            failure_reason=entity.get("error_description", "Payment failed at gateway")[:255],
        )

    wh.processed = True
    wh.processed_at = timezone.now()
    wh.save(update_fields=["processed", "processed_at"])
    return JsonResponse({"status": "ok"})


@login_required
def fee_receipt_detail(request, receipt_id):
    receipt = get_object_or_404(
        FeeReceipt.objects.select_related("payment", "student__user", "student__current_class", "student__section", "session"),
        pk=receipt_id,
    )
    _authorize_fee_access(request.user, receipt.student)
    if request.method == "POST" and "email_receipt" in request.POST:
        target_email = receipt.student.parent.user.email if receipt.student.parent else receipt.student.user.email
        send_mail(
            subject=f"Official Fee Receipt {receipt.receipt_number}",
            message=f"Dear Parent/Student,\n\nReceived INR {receipt.amount_paid} via {receipt.payment.get_payment_method_display()}.\nReceipt No: {receipt.receipt_number}\nRemaining Balance: INR {receipt.remaining_balance}\n",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[target_email],
            fail_silently=True,
        )
        receipt.emailed_to = target_email
        receipt.emailed_at = timezone.now()
        receipt.save(update_fields=["emailed_to", "emailed_at"])
        messages.success(request, f"Receipt emailed to {target_email}.")
        return redirect("payments:fee_receipt_detail", receipt_id=receipt.pk)

    return render(
        request,
        "erp/payments/fee_receipt_detail.html",
        {"receipt": receipt, "site": SchoolSiteSettings.get_solo()},
    )


@login_required
def fee_receipt_pdf(request, receipt_id):
    receipt = get_object_or_404(
        FeeReceipt.objects.select_related("payment", "student__user", "student__current_class", "student__section", "session"),
        pk=receipt_id,
    )
    _authorize_fee_access(request.user, receipt.student)
    site = SchoolSiteSettings.get_solo()
    lines = [
        f"School: {site.school_name} | {site.address}",
        f"Receipt Number: {receipt.receipt_number} | Date: {receipt.issued_at:%Y-%m-%d %H:%M}",
        f"Student: {receipt.student.user.get_full_name()} ({receipt.student.admission_number})",
        f"Class & Section: {receipt.student.current_class.name} - {receipt.student.section.name} | Session: {receipt.session.name}",
        "-" * 70,
        "Fee Heads Covered:",
    ]
    for h in receipt.fee_heads_snapshot:
        lines.append(f"  - {h.get('fee_head', h.get('title'))}: INR {h.get('applied')}")
    lines.extend([
        "-" * 70,
        f"Total Assigned: INR {receipt.total_amount} | Discount: INR {receipt.discount_amount} | Late Fee: INR {receipt.late_fee_amount}",
        f"Previous Balance: INR {receipt.previous_balance}",
        f"Amount Paid: INR {receipt.amount_paid}",
        f"Remaining Balance: INR {receipt.remaining_balance}",
        f"Payment Method: {receipt.payment.get_payment_method_display()} | Ref: {receipt.payment.gateway_payment_id or receipt.payment.payment_reference}",
        "Authorized Signature: ________________________",
    ])
    return render_simple_pdf(f"receipt_{receipt.receipt_number}.pdf", f"{site.school_name.upper()} - OFFICIAL FEE RECEIPT", lines)


@login_required
@require_POST
def refund_payment_view(request, payment_id):
    if not (request.user.is_admin_role or request.user.role == UserRole.ACCOUNTANT):
        raise PermissionDenied()
    payment = get_object_or_404(FeePayment, pk=payment_id)
    amount = Decimal(request.POST.get("amount", "0") or "0")
    reason = request.POST.get("reason", "").strip()
    try:
        refund = process_fee_refund(payment, amount, reason, request.user)
        messages.success(request, f"Refund {refund.refund_reference} of ₹{amount} processed.")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("fees:student_ledger_detail", pk=payment.ledger_id)


@login_required
def receipt_pdf(request, pk):
    txn = get_object_or_404(PaymentTransaction.objects.select_related("student_fee__student__user", "student_fee__fee_structure__category"), pk=pk)
    _authorize_fee_access(request.user, txn.student_fee.student)
    lines = [
        f"Receipt Number: {txn.receipt_number}",
        f"Date: {txn.paid_at or txn.created_at:%Y-%m-%d %H:%M}",
        f"Student: {txn.student_fee.student.user.get_full_name()} ({txn.student_fee.student.admission_number})",
        f"Fee Category: {txn.student_fee.fee_structure.category.name} - {txn.student_fee.installment_label}",
        f"Amount Paid: INR {txn.amount}",
        f"Payment Method: {txn.get_payment_method_display()}",
        f"Payment Status: {txn.get_status_display()}",
        f"Gateway Reference: {txn.razorpay_payment_id or 'Offline'}",
    ]
    return render_simple_pdf(f"receipt_{txn.receipt_number}.pdf", "AURELIA INTERNATIONAL ACADEMY - OFFICIAL FEE RECEIPT", lines)
