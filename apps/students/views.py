from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.core.utils import generate_code
from apps.reports.exports import export_queryset_to_excel, render_simple_pdf
from .forms import StudentCreateForm, StudentUpdateForm
from .models import Student, StudentTransfer


def _can_manage_students(user):
    return user.is_admin_role or user.role == UserRole.TEACHER


@login_required
def student_list(request):
    if not _can_manage_students(request.user):
        raise PermissionDenied()
    students = Student.objects.select_related("user", "current_class", "section", "parent__user").all()
    section_id = request.GET.get("section")
    if section_id:
        students = students.filter(section_id=section_id)
    return render(request, "erp/students/student_list.html", {"students": students, "selected_section": section_id})


@login_required
@transaction.atomic
def student_create(request):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    form = StudentCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        user = User.objects.create_user(
            email=cd["email"],
            password="ChangeMe@2026!",
            first_name=cd["first_name"],
            last_name=cd["last_name"],
            role=UserRole.STUDENT,
            is_email_verified=True,
        )
        student = Student.objects.create(
            user=user,
            admission_number=cd["admission_number"],
            roll_number=cd["roll_number"],
            session=cd["session"],
            current_class=cd["current_class"],
            section=cd["section"],
            date_of_birth=cd["date_of_birth"],
            gender=cd["gender"],
            admission_date=cd["admission_date"],
            address=cd["address"],
        )
        log_audit_event(
            action=AuditLog.Action.CREATE,
            module="students",
            description=f"Registered student {student.admission_number}",
            object_id=str(student.pk),
            request=request,
        )
        messages.success(request, f"Student {student.user.get_full_name()} registered.")
        return redirect("students:student_detail", pk=student.pk)
    return render(request, "erp/students/student_form.html", {"form": form, "title": "Register New Student"})


@login_required
def student_detail(request, pk):
    student = get_object_or_404(Student.objects.select_related("user", "current_class", "section", "parent__user"), pk=pk)
    # IDOR Protection: Student/Parent can only view own/child profile
    if request.user.role == UserRole.STUDENT and student.user_id != request.user.id:
        raise PermissionDenied()
    if request.user.role == UserRole.PARENT and (not student.parent or student.parent.user_id != request.user.id):
        raise PermissionDenied()

    form = StudentUpdateForm(request.POST or None, request.FILES or None, instance=student)
    if request.method == "POST":
        if not request.user.is_admin_role:
            raise PermissionDenied()
        if form.is_valid():
            form.save()
            messages.success(request, "Student profile updated.")
            return redirect("students:student_detail", pk=student.pk)

    return render(request, "erp/students/student_detail.html", {"student": student, "form": form})


@login_required
def student_id_card_pdf(request, pk):
    student = get_object_or_404(Student.objects.select_related("user", "current_class", "section", "session"), pk=pk)
    if request.user.role == UserRole.STUDENT and student.user_id != request.user.id:
        raise PermissionDenied()
    lines = [
        f"Student Name: {student.user.get_full_name()}",
        f"Admission Number: {student.admission_number}",
        f"Class & Section: {student.current_class.name} - {student.section.name}",
        f"Roll Number: {student.roll_number or 'N/A'}",
        f"Academic Session: {student.session.name}",
        f"Date of Birth: {student.date_of_birth}",
        f"Blood Group: {student.blood_group or 'N/A'}",
        f"Status: {student.get_status_display()}",
    ]
    return render_simple_pdf(f"id_card_{student.admission_number}.pdf", "AURELIA INTERNATIONAL ACADEMY - STUDENT ID CARD", lines)


@login_required
def student_export_excel(request):
    if not _can_manage_students(request.user):
        raise PermissionDenied()
    qs = Student.objects.select_related("user", "current_class", "section")
    rows = [
        [s.admission_number, s.user.get_full_name(), s.user.email, s.current_class.name, s.section.name, s.status]
        for s in qs
    ]
    return export_queryset_to_excel("students.xlsx", "Students", ["Admission No", "Name", "Email", "Class", "Section", "Status"], rows)


@login_required
def issue_transfer_certificate(request, pk):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    student = get_object_or_404(Student, pk=pk)
    if request.method == "POST":
        reason = request.POST.get("reason", "Parent relocation")
        tc_no = generate_code("TC")
        StudentTransfer.objects.create(
            student=student,
            transfer_type=StudentTransfer.TransferType.TRANSFER,
            effective_date=timezone.localdate(),
            reason=reason,
            tc_number=tc_no,
            issued_by=request.user,
        )
        student.status = Student.Status.TRANSFERRED
        student.save(update_fields=["status"])
        messages.success(request, f"Transfer Certificate {tc_no} issued.")
    return redirect("students:student_detail", pk=student.pk)
