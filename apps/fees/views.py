from datetime import timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import UserRole
from apps.academics.models import AcademicSession, SchoolClass, Section
from apps.notifications.models import Notification
from apps.payments.models import FeePayment, FeeReceipt, FeeRefund
from apps.reports.exports import export_queryset_to_excel, render_simple_pdf
from apps.students.models import Student
from .forms import (
    FeeHeadForm,
    FeeStructureForm,
    FeeStructureItemForm,
    ScholarshipForm,
    StudentDiscountForm,
)
from .models import (
    FeeAuditLog,
    FeeHead,
    FeeStructure,
    FeeStructureItem,
    LateFeeRule,
    Scholarship,
    StudentDiscount,
    StudentFee,
    StudentFeeCharge,
    StudentFeeLedger,
)
from .services import (
    adjust_student_ledger,
    allocate_fee_structure_to_student,
    apply_late_fees_for_ledger,
    approve_scholarship,
    approve_student_discount,
    copy_fee_structure_to_session,
    generate_installments_for_structure,
    log_fee_audit,
    waive_late_fee,
)


def _require_fee_admin(user):
    if not (user.is_admin_role or user.role == UserRole.ACCOUNTANT):
        raise PermissionDenied("Accountant or Administrator privileges required.")


@login_required
def fee_list(request):
    """Unified Fee Hub: Parent/Student portal for families; Ledger/Structure hub for Staff."""
    if request.user.role in (UserRole.STUDENT, UserRole.PARENT):
        students = (
            Student.objects.filter(user=request.user)
            if request.user.role == UserRole.STUDENT
            else Student.objects.filter(parent__user=request.user)
        ).select_related("user", "current_class", "section")
        ledgers = StudentFeeLedger.objects.filter(student__in=students).select_related("student__user", "session", "allocation__fee_structure").prefetch_related("charges")
        receipts = FeeReceipt.objects.filter(student__in=students).select_related("payment", "student__user")[:20]
        legacy_invoices = StudentFee.objects.filter(student__in=students).select_related("student__user", "fee_structure__category")
        return render(
            request,
            "erp/fees/parent_portal.html",
            {"students": students, "ledgers": ledgers, "receipts": receipts, "invoices": legacy_invoices},
        )

    _require_fee_admin(request.user)
    ledgers = StudentFeeLedger.objects.select_related("student__user", "student__current_class", "student__section", "session").all()[:100]
    structures = FeeStructure.objects.select_related("session", "school_class", "fee_group").all()[:50]
    legacy_invoices = StudentFee.objects.select_related("student__user", "student__current_class", "fee_structure__category")[:50]
    return render(
        request,
        "erp/fees/fee_list.html",
        {"ledgers": ledgers, "structures": structures, "invoices": legacy_invoices},
    )


# --- Fee Head Management ---
@login_required
def fee_head_list(request):
    _require_fee_admin(request.user)
    form = FeeHeadForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        head = form.save()
        log_fee_audit(user=request.user, action="FEE_HEAD_CREATED", reference_id=str(head.pk), reason=f"Created fee head {head.name}")
        messages.success(request, f"Fee Head '{head.name}' created.")
        return redirect("fees:fee_head_list")
    return render(request, "erp/fees/fee_head_list.html", {"heads": FeeHead.objects.all(), "form": form})


@login_required
@require_POST
def fee_head_toggle(request, pk):
    _require_fee_admin(request.user)
    head = get_object_or_404(FeeHead, pk=pk)
    head.is_active = not head.is_active
    head.save(update_fields=["is_active"])
    messages.info(request, f"Fee Head '{head.name}' is now {'Active' if head.is_active else 'Inactive'}.")
    return redirect("fees:fee_head_list")


@login_required
@require_POST
def fee_head_delete(request, pk):
    _require_fee_admin(request.user)
    head = get_object_or_404(FeeHead, pk=pk)
    if head.has_financial_transactions:
        messages.error(request, f"Cannot delete '{head.name}' because it is linked to fee structures or student charges.")
        return redirect("fees:fee_head_list")
    name = head.name
    head.delete()
    messages.success(request, f"Unused fee head '{name}' deleted.")
    return redirect("fees:fee_head_list")


# --- Class-wise Fee Structure Management ---
@login_required
def fee_structure_list(request):
    _require_fee_admin(request.user)
    session_id = request.GET.get("session")
    class_id = request.GET.get("school_class")
    qs = FeeStructure.objects.select_related("session", "school_class", "section", "fee_group", "late_fee_rule").all()
    if session_id:
        qs = qs.filter(session_id=session_id)
    if class_id:
        qs = qs.filter(school_class_id=class_id)

    form = FeeStructureForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        struct = form.save()
        log_fee_audit(user=request.user, action="STRUCTURE_CREATED", reference_id=str(struct.pk), reason=f"Created fee structure {struct}")
        messages.success(request, "Fee structure created. Add fee heads and installments below.")
        return redirect("fees:fee_structure_detail", pk=struct.pk)

    return render(
        request,
        "erp/fees/fee_structure_list.html",
        {
            "structures": qs,
            "form": form,
            "sessions": AcademicSession.objects.all(),
            "classes": SchoolClass.objects.all(),
        },
    )


@login_required
def fee_structure_detail(request, pk):
    _require_fee_admin(request.user)
    struct = get_object_or_404(FeeStructure.objects.select_related("session", "school_class", "late_fee_rule"), pk=pk)
    item_form = FeeStructureItemForm(request.POST or None)
    if request.method == "POST" and item_form.is_valid():
        item, _ = FeeStructureItem.objects.update_or_create(
            fee_structure=struct,
            fee_head=item_form.cleaned_data["fee_head"],
            defaults={
                "amount": item_form.cleaned_data["amount"],
                "is_optional": item_form.cleaned_data["is_optional"],
            },
        )
        struct.recalculate_total()
        messages.success(request, f"Added/updated {item.fee_head.name}.")
        return redirect("fees:fee_structure_detail", pk=struct.pk)

    return render(
        request,
        "erp/fees/fee_structure_detail.html",
        {
            "structure": struct,
            "items": struct.items.select_related("fee_head"),
            "installments": struct.installments.all(),
            "item_form": item_form,
            "sessions": AcademicSession.objects.exclude(pk=struct.session_id),
        },
    )


@login_required
@require_POST
def fee_structure_generate_installments(request, pk):
    _require_fee_admin(request.user)
    struct = get_object_or_404(FeeStructure, pk=pk)
    created = generate_installments_for_structure(struct)
    messages.success(request, f"Generated {len(created)} installment(s) for {struct.school_class.name}.")
    return redirect("fees:fee_structure_detail", pk=struct.pk)


@login_required
@require_POST
def fee_structure_publish(request, pk):
    _require_fee_admin(request.user)
    struct = get_object_or_404(FeeStructure, pk=pk)
    struct.status = FeeStructure.Status.ACTIVE
    struct.is_published = True
    struct.approved_by = request.user
    struct.save(update_fields=["status", "is_published", "approved_by", "updated_at"])
    messages.success(request, "Fee structure approved and published.")
    return redirect("fees:fee_structure_detail", pk=struct.pk)


@login_required
@require_POST
def fee_structure_copy(request, pk):
    _require_fee_admin(request.user)
    source = get_object_or_404(FeeStructure, pk=pk)
    target_session = get_object_or_404(AcademicSession, pk=request.POST.get("target_session"))
    new_struct = copy_fee_structure_to_session(source, target_session, user=request.user)
    messages.success(request, f"Copied structure to {target_session.name} as DRAFT for review.")
    return redirect("fees:fee_structure_detail", pk=new_struct.pk)


@login_required
@require_POST
def fee_structure_allocate_class(request, pk):
    _require_fee_admin(request.user)
    struct = get_object_or_404(FeeStructure, pk=pk)
    if not struct.is_published or struct.status != FeeStructure.Status.ACTIVE:
        messages.error(request, "Publish the fee structure before allocating to students.")
        return redirect("fees:fee_structure_detail", pk=struct.pk)

    students = Student.objects.filter(current_class=struct.school_class, status=Student.Status.ACTIVE)
    if struct.section_id:
        students = students.filter(section_id=struct.section_id)
    if struct.student_category and struct.student_category != "ALL":
        students = students.filter(student_category=struct.student_category)

    count = 0
    for st in students:
        allocate_fee_structure_to_student(st, struct, user=request.user)
        count += 1
    messages.success(request, f"Allocated fee structure to {count} student(s).")
    return redirect("fees:fee_structure_detail", pk=struct.pk)


# --- Student Fee Ledger ---
@login_required
def student_ledger_detail(request, pk):
    ledger = get_object_or_404(
        StudentFeeLedger.objects.select_related("student__user", "student__current_class", "student__section", "session", "allocation__fee_structure"),
        pk=pk,
    )
    if request.user.role == UserRole.STUDENT and ledger.student.user_id != request.user.id:
        raise PermissionDenied()
    if request.user.role == UserRole.PARENT and (not ledger.student.parent or ledger.student.parent.user_id != request.user.id):
        raise PermissionDenied()

    apply_late_fees_for_ledger(ledger)
    ledger.refresh_from_db()

    if request.method == "POST":
        _require_fee_admin(request.user)
        adj_amount = Decimal(request.POST.get("adjustment_amount", "0") or "0")
        reason = request.POST.get("reason", "").strip()
        if not reason:
            messages.error(request, "Adjustment reason is mandatory.")
        else:
            adjust_student_ledger(ledger, adj_amount, request.user, reason)
            messages.success(request, f"Ledger adjusted by ₹{adj_amount}.")
        return redirect("fees:student_ledger_detail", pk=ledger.pk)

    return render(
        request,
        "erp/fees/student_ledger_detail.html",
        {
            "ledger": ledger,
            "charges": ledger.charges.select_related("fee_head").all(),
            "payments": ledger.payments.all(),
            "refunds": ledger.refunds.all(),
            "audit_logs": FeeAuditLog.objects.filter(student=ledger.student)[:15],
        },
    )


@login_required
@require_POST
def waive_charge_late_fee(request, charge_id):
    _require_fee_admin(request.user)
    charge = get_object_or_404(StudentFeeCharge, pk=charge_id)
    reason = request.POST.get("reason", "").strip()
    if not reason:
        messages.error(request, "Waiver reason is mandatory.")
    else:
        waive_late_fee(charge, request.user, reason)
        messages.success(request, f"Late fee waived for '{charge.title}'.")
    return redirect("fees:student_ledger_detail", pk=charge.ledger_id)


# --- Discounts & Scholarships ---
@login_required
def discount_list(request):
    _require_fee_admin(request.user)
    disc_form = StudentDiscountForm(request.POST or None, request.FILES or None, prefix="disc")
    sch_form = ScholarshipForm(request.POST or None, prefix="sch")

    if request.method == "POST":
        if "submit_discount" in request.POST and disc_form.is_valid():
            disc_form.save()
            messages.success(request, "Discount request submitted for approval.")
            return redirect("fees:discount_list")
        if "submit_scholarship" in request.POST and sch_form.is_valid():
            sch_form.save()
            messages.success(request, "Scholarship submitted for approval.")
            return redirect("fees:discount_list")

    return render(
        request,
        "erp/fees/discount_list.html",
        {
            "discounts": StudentDiscount.objects.select_related("student__user", "session", "approved_by").all(),
            "scholarships": Scholarship.objects.select_related("student__user", "session", "approved_by").all(),
            "disc_form": disc_form,
            "sch_form": sch_form,
        },
    )


@login_required
@require_POST
def approve_discount_view(request, pk):
    _require_fee_admin(request.user)
    disc = get_object_or_404(StudentDiscount, pk=pk)
    approve_student_discount(disc, request.user)
    messages.success(request, f"Approved {disc.get_category_display()} for {disc.student.user.get_full_name()}.")
    return redirect("fees:discount_list")


@login_required
@require_POST
def approve_scholarship_view(request, pk):
    _require_fee_admin(request.user)
    sch = get_object_or_404(Scholarship, pk=pk)
    approve_scholarship(sch, request.user)
    messages.success(request, f"Approved scholarship '{sch.name}' for {sch.student.user.get_full_name()}.")
    return redirect("fees:discount_list")


# --- Defaulter Management ---
@login_required
def defaulter_dashboard(request):
    _require_fee_admin(request.user)
    today = timezone.localdate()
    class_id = request.GET.get("school_class")
    q = request.GET.get("q", "").strip()

    overdue_charges = StudentFeeCharge.objects.filter(
        due_date__lt=today
    ).exclude(
        status__in=[StudentFeeCharge.Status.PAID, StudentFeeCharge.Status.WAIVED]
    ).select_related("ledger__student__user", "ledger__student__current_class", "ledger__student__parent__user")

    if class_id:
        overdue_charges = overdue_charges.filter(ledger__student__current_class_id=class_id)
    if q:
        overdue_charges = overdue_charges.filter(
            Q(ledger__student__user__first_name__icontains=q)
            | Q(ledger__student__user__last_name__icontains=q)
            | Q(ledger__student__admission_number__icontains=q)
        )

    defaulters_map = {}
    for ch in overdue_charges:
        bal = ch.balance_due
        if bal <= Decimal("0.00"):
            continue
        ldg = ch.ledger
        st = ldg.student
        entry = defaulters_map.setdefault(
            ldg.pk,
            {
                "ledger": ldg,
                "student": st,
                "overdue_amount": Decimal("0.00"),
                "earliest_due": ch.due_date,
                "days_overdue": (today - ch.due_date).days,
            },
        )
        entry["overdue_amount"] += bal
        if ch.due_date < entry["earliest_due"]:
            entry["earliest_due"] = ch.due_date
            entry["days_overdue"] = (today - ch.due_date).days

    defaulters = list(defaulters_map.values())
    return render(
        request,
        "erp/fees/defaulter_dashboard.html",
        {"defaulters": defaulters, "classes": SchoolClass.objects.all(), "q": q, "selected_class": class_id},
    )


@login_required
@require_POST
def send_defaulter_reminder(request, ledger_id):
    _require_fee_admin(request.user)
    ledger = get_object_or_404(StudentFeeLedger.objects.select_related("student__user", "student__parent__user"), pk=ledger_id)
    recipient = ledger.student.parent.user if ledger.student.parent else ledger.student.user
    Notification.objects.create(
        recipient=recipient,
        title=f"Fee Payment Reminder — {ledger.student.user.get_full_name()}",
        message=f"Outstanding fee balance of ₹{ledger.outstanding_amount} is overdue. Please settle at the earliest.",
        channel=Notification.Channel.EMAIL,
        link_url="/erp/fees/",
    )
    messages.success(request, f"Fee reminder sent to {recipient.email}.")
    return redirect("fees:defaulter_dashboard")


# --- 15 Financial Reports Hub ---
@login_required
def fee_reports_hub(request):
    _require_fee_admin(request.user)
    today = timezone.localdate()
    month_start = today.replace(day=1)

    report_type = request.GET.get("report", "summary")
    export_fmt = request.GET.get("export", "")

    payments_qs = FeePayment.objects.filter(status=FeePayment.Status.SUCCESS).select_related("student__user", "student__current_class")
    daily_total = payments_qs.filter(paid_at__date=today).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    monthly_total = payments_qs.filter(paid_at__date__gte=month_start).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    annual_total = payments_qs.filter(paid_at__year=today.year).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")

    mode_breakdown = {
        "CASH": payments_qs.filter(payment_method="CASH").aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
        "UPI": payments_qs.filter(payment_method="UPI").aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
        "RAZORPAY": payments_qs.filter(payment_method="RAZORPAY").aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
        "OTHER": payments_qs.exclude(payment_method__in=["CASH", "UPI", "RAZORPAY"]).aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
    }

    if export_fmt == "excel":
        rows = [
            [p.payment_reference, p.student.admission_number, p.student.user.get_full_name(), p.student.current_class.name, float(p.amount), p.payment_method, str(p.paid_at.date() if p.paid_at else p.created_at.date())]
            for p in payments_qs[:500]
        ]
        return export_queryset_to_excel(
            f"fee_report_{report_type}.xlsx",
            "FeeReport",
            ["Payment Ref", "Admission No", "Student", "Class", "Amount", "Mode", "Date"],
            rows,
        )
    if export_fmt == "pdf":
        lines = [
            f"Report Type: {report_type.upper()}",
            f"Today's Collection: INR {daily_total}",
            f"Monthly Collection: INR {monthly_total}",
            f"Annual Collection: INR {annual_total}",
            f"Cash: INR {mode_breakdown['CASH']} | UPI: INR {mode_breakdown['UPI']} | Razorpay: INR {mode_breakdown['RAZORPAY']}",
            "-" * 70,
        ]
        for p in payments_qs[:40]:
            lines.append(f"{p.payment_reference} | {p.student.admission_number} | INR {p.amount} | {p.payment_method}")
        return render_simple_pdf(f"fee_report_{report_type}.pdf", "AURELIA SCHOOL ERP - FINANCIAL REPORT", lines)

    return render(
        request,
        "erp/fees/reports_hub.html",
        {
            "report_type": report_type,
            "daily_total": daily_total,
            "monthly_total": monthly_total,
            "annual_total": annual_total,
            "mode_breakdown": mode_breakdown,
            "payments": payments_qs[:50],
            "ledgers": StudentFeeLedger.objects.select_related("student__user", "student__current_class", "session")[:50],
            "discounts": StudentDiscount.objects.select_related("student__user")[:30],
            "scholarships": Scholarship.objects.select_related("student__user")[:30],
            "refunds": FeeRefund.objects.select_related("payment__student__user")[:30],
            "failed_payments": FeePayment.objects.filter(status=FeePayment.Status.FAILED).select_related("student__user")[:20],
        },
    )
