import json
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from apps.accounts.models import UserRole
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.fees.models import StudentFee
from apps.reports.exports import render_simple_pdf
from .models import PaymentTransaction, Refund
from .razorpay_service import create_razorpay_order, verify_razorpay_signature, verify_webhook_signature


def _authorize_fee_access(user, student_fee: StudentFee):
    if user.is_admin_role or user.role == UserRole.ACCOUNTANT:
        return
    if user.role == UserRole.STUDENT and student_fee.student.user_id == user.id:
        return
    if user.role == UserRole.PARENT and student_fee.student.parent and student_fee.student.parent.user_id == user.id:
        return
    raise PermissionDenied("You are not authorized to access this fee invoice.")


@login_required
def pay_fee(request, fee_id):
    fee = get_object_or_404(StudentFee.objects.select_related("student__user", "fee_structure__category"), pk=fee_id)
    _authorize_fee_access(request.user, fee)

    if fee.balance_due <= 0:
        messages.info(request, "This invoice is already paid in full.")
        return redirect("fees:fee_list")

    if request.method == "POST" and (request.user.is_admin_role or request.user.role == UserRole.ACCOUNTANT):
        # Offline payment recording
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
        {
            "fee": fee,
            "txn": txn,
            "order": order,
            "razorpay_key_id": settings.RAZORPAY_KEY_ID,
        },
    )


@login_required
@require_POST
@transaction.atomic
def verify_payment(request):
    order_id = request.POST.get("razorpay_order_id", "")
    payment_id = request.POST.get("razorpay_payment_id", "")
    signature = request.POST.get("razorpay_signature", "")

    txn = get_object_or_404(PaymentTransaction, razorpay_order_id=order_id)
    _authorize_fee_access(request.user, txn.student_fee)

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

        log_audit_event(
            action=AuditLog.Action.PAYMENT,
            module="payments",
            description=f"Verified Razorpay payment {txn.receipt_number} ({payment_id})",
            object_id=str(txn.pk),
            request=request,
        )

    messages.success(request, f"Payment verified! Receipt {txn.receipt_number} generated.")
    return redirect("payments:receipt_pdf", pk=txn.pk)


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    """Secure Razorpay webhook handler verifying X-Razorpay-Signature."""
    sig = request.META.get("HTTP_X_RAZORPAY_SIGNATURE", "")
    if not verify_webhook_signature(request.body, sig):
        return HttpResponseForbidden("Invalid webhook signature")

    payload = json.loads(request.body.decode("utf-8"))
    if payload.get("event") == "payment.captured":
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment_id = entity.get("id")
        if order_id:
            with transaction.atomic():
                txn = PaymentTransaction.objects.filter(razorpay_order_id=order_id).first()
                if txn and txn.status != PaymentTransaction.Status.SUCCESS:
                    txn.razorpay_payment_id = payment_id or ""
                    txn.status = PaymentTransaction.Status.SUCCESS
                    txn.paid_at = timezone.now()
                    txn.save()
                    fee = txn.student_fee
                    fee.paid_amount += txn.amount
                    fee.save(update_fields=["paid_amount"])
                    fee.update_status()
    return JsonResponse({"status": "ok"})


@login_required
def receipt_pdf(request, pk):
    txn = get_object_or_404(PaymentTransaction.objects.select_related("student_fee__student__user", "student_fee__fee_structure__category"), pk=pk)
    _authorize_fee_access(request.user, txn.student_fee)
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
