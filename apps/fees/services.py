"""Decimal-safe financial calculation, allocation, late-fee, and discount services."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from apps.academics.models import AcademicSession
from .models import (
    FeeAuditLog,
    FeeInstallment,
    FeeStructure,
    FeeStructureItem,
    Scholarship,
    StudentDiscount,
    StudentFeeAllocation,
    StudentFeeCharge,
    StudentFeeLedger,
)


def log_fee_audit(*, user=None, student=None, action: str, reference_id: str = "", amount: Decimal | None = None, reason: str, metadata: dict | None = None):
    return FeeAuditLog.objects.create(
        user=user,
        student=student,
        action=action,
        reference_id=str(reference_id),
        amount=amount,
        reason=reason,
        metadata=metadata or {},
    )


@transaction.atomic
def generate_installments_for_structure(structure: FeeStructure, base_date: date | None = None) -> list[FeeInstallment]:
    """Generate balanced installment schedules using exact Decimal arithmetic."""
    total = structure.total_heads_amount
    if total <= Decimal("0.00"):
        return []

    freq_counts = {
        FeeStructure.Frequency.MONTHLY: (12, 30, "Month"),
        FeeStructure.Frequency.QUARTERLY: (4, 90, "Quarter"),
        FeeStructure.Frequency.HALF_YEARLY: (2, 180, "Half-Year"),
        FeeStructure.Frequency.ANNUAL: (1, 365, "Annual"),
        FeeStructure.Frequency.ONE_TIME: (1, 0, "One-Time"),
    }
    count, step_days, prefix = freq_counts.get(structure.frequency, (1, 0, "Installment"))
    start = base_date or structure.applicable_from or structure.session.start_date

    structure.installments.all().delete()
    per_part = (total / Decimal(count)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    created = []
    running = Decimal("0.00")

    for idx in range(1, count + 1):
        amt = (total - running) if idx == count else per_part
        running += amt
        due = start + timedelta(days=step_days * (idx - 1))
        inst = FeeInstallment.objects.create(
            fee_structure=structure,
            session=structure.session,
            school_class=structure.school_class,
            name=f"{prefix} {idx}" if count > 1 else f"{prefix} Payment",
            installment_number=idx,
            amount=amt,
            due_date=due,
            late_fee_rule=structure.late_fee_rule,
        )
        created.append(inst)
    return created


@transaction.atomic
def copy_fee_structure_to_session(source: FeeStructure, target_session: AcademicSession, user=None) -> FeeStructure:
    """Copy a fee structure into another academic year as a DRAFT for review before publishing."""
    new_struct = FeeStructure.objects.create(
        session=target_session,
        school_class=source.school_class,
        section=source.section,
        student_category=source.student_category,
        fee_group=source.fee_group,
        category=source.category,
        name=source.name or f"{source.school_class.name} ({target_session.name})",
        amount=source.amount,
        frequency=source.frequency,
        due_day=source.due_day,
        late_fee_per_day=source.late_fee_per_day,
        late_fee_rule=source.late_fee_rule,
        status=FeeStructure.Status.DRAFT,
        is_published=False,
        copied_from=source,
    )
    for item in source.items.select_related("fee_head"):
        FeeStructureItem.objects.create(
            fee_structure=new_struct,
            fee_head=item.fee_head,
            amount=item.amount,
            is_optional=item.is_optional,
        )
    for inst in source.installments.all():
        FeeInstallment.objects.create(
            fee_structure=new_struct,
            session=target_session,
            school_class=source.school_class,
            name=inst.name,
            installment_number=inst.installment_number,
            amount=inst.amount,
            due_date=inst.due_date + timedelta(days=365),
            late_fee_rule=inst.late_fee_rule,
        )
    log_fee_audit(
        user=user,
        action="STRUCTURE_COPIED",
        reference_id=str(new_struct.pk),
        amount=new_struct.amount,
        reason=f"Copied from structure #{source.pk} ({source.session.name}) to {target_session.name} as DRAFT",
    )
    return new_struct


@transaction.atomic
def allocate_fee_structure_to_student(student, structure: FeeStructure, user=None) -> StudentFeeLedger:
    """Allocate a FeeStructure to a student, preserving an immutable historical snapshot."""
    items = list(structure.items.select_related("fee_head"))
    installments = list(structure.installments.all())

    snapshot = {
        "structure_id": structure.pk,
        "name": str(structure),
        "frequency": structure.frequency,
        "items": [{"head": i.fee_head.name, "code": i.fee_head.code, "amount": str(i.amount)} for i in items],
        "installments": [{"name": ins.name, "amount": str(ins.amount), "due_date": str(ins.due_date)} for ins in installments],
    }
    total_amt = structure.total_heads_amount

    allocation, created = StudentFeeAllocation.objects.get_or_create(
        student=student,
        session=structure.session,
        fee_structure=structure,
        defaults={
            "structure_snapshot": snapshot,
            "total_assigned": total_amt,
            "allocated_by": user,
            "is_active": True,
        },
    )

    ledger, _ = StudentFeeLedger.objects.get_or_create(
        student=student,
        session=structure.session,
        defaults={"allocation": allocation},
    )
    if not ledger.allocation:
        ledger.allocation = allocation
        ledger.save(update_fields=["allocation"])

    if created:
        if installments:
            for ins in installments:
                StudentFeeCharge.objects.create(
                    ledger=ledger,
                    installment=ins,
                    fee_head=items[0].fee_head if items else None,
                    title=ins.name,
                    due_date=ins.due_date,
                    amount=ins.amount,
                )
        elif items:
            due = structure.applicable_from or structure.session.start_date
            for item in items:
                StudentFeeCharge.objects.create(
                    ledger=ledger,
                    fee_head=item.fee_head,
                    title=item.fee_head.name,
                    due_date=due,
                    amount=item.amount,
                )
        else:
            StudentFeeCharge.objects.create(
                ledger=ledger,
                title=structure.name or "Tuition Fee",
                due_date=structure.applicable_from or structure.session.start_date,
                amount=total_amt,
            )

        # Apply any already-approved discounts/scholarships for this student & session
        for disc in StudentDiscount.objects.filter(student=student, session=structure.session, status=StudentDiscount.Status.APPROVED):
            _apply_discount_to_ledger(ledger, disc.discount_type == "PERCENT", disc.value)
        for sch in Scholarship.objects.filter(student=student, session=structure.session, status=Scholarship.Status.APPROVED):
            _apply_discount_to_ledger(ledger, sch.is_percentage, sch.value)

        ledger.recalculate_from_charges()
        log_fee_audit(
            user=user,
            student=student,
            action="ALLOCATE_FEE",
            reference_id=str(allocation.pk),
            amount=total_amt,
            reason=f"Allocated fee structure '{structure}' to {student.admission_number}",
        )
    return ledger


def _apply_discount_to_ledger(ledger: StudentFeeLedger, is_percentage: bool, value: Decimal):
    """Apply a discount/scholarship across pending charges without exceeding charge amounts."""
    charges = list(ledger.charges.exclude(status=StudentFeeCharge.Status.WAIVED))
    if not charges:
        return
    if is_percentage:
        for c in charges:
            disc = (c.amount * value / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            c.discount_amount = min(c.amount, c.discount_amount + disc)
            c.save(update_fields=["discount_amount", "updated_at"])
            c.update_status()
    else:
        remaining = value
        for c in charges:
            if remaining <= Decimal("0.00"):
                break
            headroom = max(Decimal("0.00"), c.amount - c.discount_amount)
            give = min(headroom, remaining)
            c.discount_amount += give
            remaining -= give
            c.save(update_fields=["discount_amount", "updated_at"])
            c.update_status()


@transaction.atomic
def approve_student_discount(discount: StudentDiscount, approver) -> StudentDiscount:
    if discount.status == StudentDiscount.Status.APPROVED:
        return discount
    discount.status = StudentDiscount.Status.APPROVED
    discount.approved_by = approver
    discount.approved_at = timezone.now()
    discount.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

    ledger = StudentFeeLedger.objects.filter(student=discount.student, session=discount.session).first()
    if ledger:
        _apply_discount_to_ledger(ledger, discount.discount_type == "PERCENT", discount.value)
        ledger.recalculate_from_charges()

    log_fee_audit(
        user=approver,
        student=discount.student,
        action="APPROVE_DISCOUNT",
        reference_id=str(discount.pk),
        amount=discount.value,
        reason=f"Approved {discount.get_category_display()}: {discount.reason}",
    )
    return discount


@transaction.atomic
def approve_scholarship(scholarship: Scholarship, approver) -> Scholarship:
    if scholarship.status == Scholarship.Status.APPROVED:
        return scholarship
    scholarship.status = Scholarship.Status.APPROVED
    scholarship.approved_by = approver
    scholarship.save(update_fields=["status", "approved_by", "updated_at"])

    ledger = StudentFeeLedger.objects.filter(student=scholarship.student, session=scholarship.session).first()
    if ledger:
        _apply_discount_to_ledger(ledger, scholarship.is_percentage, scholarship.value)
        ledger.recalculate_from_charges()

    log_fee_audit(
        user=approver,
        student=scholarship.student,
        action="APPROVE_SCHOLARSHIP",
        reference_id=str(scholarship.pk),
        amount=scholarship.value,
        reason=f"Approved scholarship {scholarship.name}",
    )
    return scholarship


@transaction.atomic
def apply_late_fees_for_ledger(ledger: StudentFeeLedger | None = None, as_of_date: date | None = None) -> int:
    """Apply late fees once per overdue charge using configured LateFeeRule."""
    ref = as_of_date or timezone.localdate()
    qs = StudentFeeCharge.objects.select_related("ledger", "installment__late_fee_rule", "ledger__allocation__fee_structure__late_fee_rule")
    if ledger:
        qs = qs.filter(ledger=ledger)
    qs = qs.filter(
        due_date__lt=ref,
        late_fee_applied=False,
        late_fee_waived=False,
    ).exclude(status__in=[StudentFeeCharge.Status.PAID, StudentFeeCharge.Status.WAIVED])

    updated_ledgers = set()
    applied_count = 0
    for charge in qs:
        rule = None
        if charge.installment and charge.installment.late_fee_rule:
            rule = charge.installment.late_fee_rule
        elif charge.ledger.allocation and charge.ledger.allocation.fee_structure.late_fee_rule:
            rule = charge.ledger.allocation.fee_structure.late_fee_rule
        if not rule:
            continue
        penalty = rule.compute_penalty(charge.due_date, as_of_date=ref)
        if penalty > Decimal("0.00"):
            charge.late_fee_amount = penalty
            charge.late_fee_applied = True
            charge.status = StudentFeeCharge.Status.OVERDUE
            charge.save(update_fields=["late_fee_amount", "late_fee_applied", "status", "updated_at"])
            updated_ledgers.add(charge.ledger)
            applied_count += 1
            log_fee_audit(
                student=charge.ledger.student,
                action="LATE_FEE_APPLIED",
                reference_id=str(charge.pk),
                amount=penalty,
                reason=f"Applied late fee via rule '{rule.name}' for '{charge.title}'",
            )

    for ldg in updated_ledgers:
        ldg.recalculate_from_charges()
    return applied_count


@transaction.atomic
def waive_late_fee(charge: StudentFeeCharge, user, reason: str):
    if not reason or not reason.strip():
        raise ValueError("A mandatory reason is required to waive a late fee.")
    charge.late_fee_waived = True
    charge.save(update_fields=["late_fee_waived", "updated_at"])
    charge.update_status()
    charge.ledger.recalculate_from_charges()
    log_fee_audit(
        user=user,
        student=charge.ledger.student,
        action="LATE_FEE_WAIVED",
        reference_id=str(charge.pk),
        amount=charge.late_fee_amount,
        reason=reason.strip(),
    )


@transaction.atomic
def adjust_student_ledger(ledger: StudentFeeLedger, adjustment_amount: Decimal, user, reason: str):
    if not reason or not reason.strip():
        raise ValueError("A mandatory reason is required for ledger adjustment.")
    ledger.total_adjusted += adjustment_amount
    ledger.save(update_fields=["total_adjusted", "updated_at"])
    log_fee_audit(
        user=user,
        student=ledger.student,
        action="LEDGER_ADJUSTMENT",
        reference_id=str(ledger.pk),
        amount=adjustment_amount,
        reason=reason.strip(),
    )
