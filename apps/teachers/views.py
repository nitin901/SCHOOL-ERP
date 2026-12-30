from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.models import UserRole
from .models import TeacherLeave, TeacherProfile


@login_required
def teacher_list(request):
    teachers = TeacherProfile.objects.select_related("user", "department", "class_teacher_of").all()
    return render(request, "erp/teachers/teacher_list.html", {"teachers": teachers})


@login_required
@require_POST
def leave_action(request, pk, decision):
    if request.user.role not in (UserRole.PRINCIPAL, UserRole.VICE_PRINCIPAL, UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN, UserRole.HR_MANAGER):
        raise PermissionDenied()
    leave = get_object_or_404(TeacherLeave, pk=pk)
    if decision in (TeacherLeave.Status.APPROVED, TeacherLeave.Status.REJECTED):
        leave.status = decision
        leave.reviewed_by = request.user
        leave.save(update_fields=["status", "reviewed_by", "updated_at"])
        messages.success(request, f"Leave request {decision.lower()}.")
    return redirect("reports:principal_dashboard")
