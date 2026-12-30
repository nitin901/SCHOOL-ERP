from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.models import UserRole
from apps.reports.exports import render_simple_pdf
from .models import PayrollRecord, SalaryStructure


def _can_manage_payroll(user):
    return user.is_admin_role or user.role in (UserRole.HR_MANAGER, UserRole.ACCOUNTANT)


@login_required
def payroll_list(request):
    if not _can_manage_payroll(request.user):
        raise PermissionDenied()
    return render(
        request,
        "erp/payroll/payroll_list.html",
        {
            "structures": SalaryStructure.objects.select_related("user").all(),
            "records": PayrollRecord.objects.select_related("user").all()[:50],
        },
    )


@login_required
@require_POST
def generate_monthly_payroll(request):
    if not _can_manage_payroll(request.user):
        raise PermissionDenied()
    today = timezone.localdate()
    count = 0
    for s in SalaryStructure.objects.select_related("user"):
        _, created = PayrollRecord.objects.get_or_create(
            user=s.user,
            month=today.month,
            year=today.year,
            defaults={
                "gross_salary": s.gross_salary,
                "total_deductions": s.total_deductions,
                "net_salary": s.net_salary,
                "status": PayrollRecord.Status.PAID,
                "paid_on": today,
                "generated_by": request.user,
            },
        )
        if created:
            count += 1
    messages.success(request, f"Generated {count} new payroll records for {today:%B %Y}.")
    return redirect("payroll:payroll_list")


@login_required
def payslip_pdf(request, pk):
    rec = get_object_or_404(PayrollRecord.objects.select_related("user"), pk=pk)
    if not _can_manage_payroll(request.user) and rec.user_id != request.user.id:
        raise PermissionDenied()
    lines = [
        f"Employee: {rec.user.get_full_name()} ({rec.user.get_role_display()})",
        f"Pay Period: {rec.month:02d}/{rec.year}",
        f"Gross Salary: INR {rec.gross_salary}",
        f"Total Deductions: INR {rec.total_deductions}",
        f"Net Salary Paid: INR {rec.net_salary}",
        f"Status: {rec.get_status_display()} | Paid On: {rec.paid_on or 'Pending'}",
    ]
    return render_simple_pdf(f"payslip_{rec.month}_{rec.year}.pdf", "AURELIA INTERNATIONAL ACADEMY - SALARY PAYSLIP", lines)
