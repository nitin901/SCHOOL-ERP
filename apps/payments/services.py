"""Transactional payment confirmation, receipt generation, and refund services."""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.fees.models import StudentFeeCharge, StudentFeeLedger
from apps.fees.services import log_fee_audit
from .models import FeePayment, FeeReceipt, FeeRefund


@transaction.atomic
def confirm_fee_payment(
    payment_id: int,
    *,
    gateway_payment_id: str = "",
    gateway_signature: str = "",
    collected_by=None,
) -> FeeReceipt:
    """Confirm a FeePayment atomically with row locking, prevent duplicates, and issue FeeReceipt."""
    payment = FeePayment.objects.select_for_update().select_related("student", "ledger", "charge").get(pk=payment_id)

    # Idempotency: never double-apply an already confirmed payment
    if payment.status == FeePayment.Status.SUCCESS and hasattr(payment, "receipt"):
        return payment.receipt

    ledger = StudentFeeLedger.objects.select_for_update().get(pk=payment.ledger_id)
    previous_balance = ledger.outstanding_amount

    payment.status = FeePayment.Status.SUCCESS
    if gateway_payment_id:
        payment.gateway_payment_id = gateway_payment_id
    if gateway_signature:
        payment.gateway_signature = gateway_signature
    if collected_by:
        payment.collected_by = collected_by
    payment.paid_at = timezone.now()
    payment.save()

    # Apply payment to target charge or FIFO across unpaid charges
    remaining_to_apply = payment.amount
    heads_snapshot = []

    if payment.charge_id:
        target_charges = [StudentFeeCharge.objects.select_for_update().get(pk=payment.charge_id)]
    else:
        target_charges = list(
            ledger.charges.select_for_update()
            .exclude(status__in=[StudentFeeCharge.Status.PAID, StudentFeeCharge.Status.WAIVED])
            .order_by("due_date", "id")
        )

    for charge in target_charges:
        if remaining_to_apply <= Decimal("0.00"):
            break
        due = charge.balance_due
        if due <= Decimal("0.00"):
            continue
        applied = min(due, remaining_to_apply)
        charge.paid_amount += applied
        charge.save(update_fields=["paid_amount", "updated_at"])
        charge.update_status()
        remaining_to_apply -= applied
        heads_snapshot.append({
            "title": charge.title,
            "fee_head": charge.fee_head.name if charge.fee_head else charge.title,
            "applied": str(applied),
        })

    # Overpayment credit handling
    if remaining_to_apply > Decimal("0.00"):
        ledger.credit_balance += remaining_to_apply
        ledger.save(update_fields=["credit_balance", "updated_at"])

    ledger.recalculate_from_charges()
    remaining_balance = ledger.outstanding_amount

    receipt, _ = FeeReceipt.objects.get_or_create(
        payment=payment,
        defaults={
            "student": payment.student,
            "session": ledger.session,
            "total_amount": ledger.total_assigned,
            "discount_amount": ledger.total_discount,
            "late_fee_amount": ledger.total_late_fee,
            "amount_paid": payment.amount,
            "previous_balance": previous_balance,
            "remaining_balance": remaining_balance,
            "fee_heads_snapshot": heads_snapshot,
        },
    )

    log_fee_audit(
        user=collected_by or payment.collected_by,
        student=payment.student,
        action="PAYMENT_CONFIRMED",
        reference_id=receipt.receipt_number,
        amount=payment.amount,
        reason=f"Confirmed {payment.get_payment_method_display()} payment ({payment.payment_reference})",
    )
    return receipt


@transaction.atomic
def process_fee_refund(payment: FeePayment, amount: Decimal, reason: str, user) -> FeeRefund:
    """Process a verified refund against a confirmed FeePayment."""
    payment = FeePayment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != FeePayment.Status.SUCCESS:
        raise ValueError("Only confirmed payments can be refunded.")
    if amount <= Decimal("0.00") or amount > payment.amount:
        raise ValueError("Refund amount must be positive and cannot exceed original payment.")
    if not reason or not reason.strip():
        raise ValueError("Refund reason is mandatory.")

    ledger = StudentFeeLedger.objects.select_for_update().get(pk=payment.ledger_id)
    refund = FeeRefund.objects.create(
        payment=payment,
        ledger=ledger,
        amount=amount,
        reason=reason.strip(),
        status=FeeRefund.Status.PROCESSED,
        processed_by=user,
    )
    ledger.total_refunded += amount
    ledger.save(update_fields=["total_refunded", "updated_at"])
    if amount == payment.amount:
        payment.status = FeePayment.Status.REFUNDED
        payment.save(update_fields=["status", "updated_at"])

    log_fee_audit(
        user=user,
        student=payment.student,
        action="FEE_REFUND",
        reference_id=refund.refund_reference,
        amount=amount,
        reason=reason.strip(),
    )
    return refund
