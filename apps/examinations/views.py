from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.models import UserRole
from apps.reports.exports import render_simple_pdf
from apps.students.models import Student
from .models import Exam, ExamMark, ExamResult, ExamSchedule
from .services import compute_exam_results


def _can_manage_exams(user):
    return user.is_admin_role or user.role in (UserRole.TEACHER, UserRole.EXAM_CONTROLLER)


@login_required
def exam_list(request):
    exams = Exam.objects.select_related("session").all()
    return render(request, "erp/examinations/exam_list.html", {"exams": exams})


@login_required
def exam_detail(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    schedules = exam.schedules.select_related("school_class", "subject").all()
    results = exam.results.select_related("student__user", "student__current_class").all()
    return render(request, "erp/examinations/exam_detail.html", {"exam": exam, "schedules": schedules, "results": results})


@login_required
def marks_entry(request, schedule_id):
    if not _can_manage_exams(request.user):
        raise PermissionDenied()
    schedule = get_object_or_404(ExamSchedule.objects.select_related("exam", "school_class", "subject"), pk=schedule_id)
    students = Student.objects.filter(current_class=schedule.school_class, status=Student.Status.ACTIVE).select_related("user")

    if request.method == "POST":
        for st in students:
            th = Decimal(request.POST.get(f"theory_{st.pk}", "0") or "0")
            pr = Decimal(request.POST.get(f"practical_{st.pk}", "0") or "0")
            in_m = Decimal(request.POST.get(f"internal_{st.pk}", "0") or "0")
            absent = request.POST.get(f"absent_{st.pk}") == "on"
            ExamMark.objects.update_or_create(
                schedule=schedule,
                student=st,
                defaults={"theory_marks": th, "practical_marks": pr, "internal_marks": in_m, "is_absent": absent},
            )
        compute_exam_results(schedule.exam)
        messages.success(request, "Marks saved and exam results recalculated.")
        return redirect("examinations:exam_detail", pk=schedule.exam_id)

    existing = {m.student_id: m for m in ExamMark.objects.filter(schedule=schedule)}
    return render(request, "erp/examinations/marks_entry.html", {"schedule": schedule, "students": students, "existing": existing})


@login_required
@require_POST
def publish_results(request, pk):
    if not (request.user.is_admin_role or request.user.role == UserRole.EXAM_CONTROLLER):
        raise PermissionDenied()
    exam = get_object_or_404(Exam, pk=pk)
    compute_exam_results(exam)
    exam.is_published = True
    exam.save(update_fields=["is_published"])
    messages.success(request, f"Results published for {exam.name}.")
    return redirect("examinations:exam_detail", pk=exam.pk)


@login_required
def report_card_pdf(request, exam_id, student_id):
    exam = get_object_or_404(Exam, pk=exam_id)
    student = get_object_or_404(Student.objects.select_related("user", "current_class", "section"), pk=student_id)
    if request.user.role == UserRole.STUDENT and student.user_id != request.user.id:
        raise PermissionDenied()
    if request.user.role == UserRole.PARENT and (not student.parent or student.parent.user_id != request.user.id):
        raise PermissionDenied()

    marks = ExamMark.objects.filter(schedule__exam=exam, student=student).select_related("schedule__subject")
    result = ExamResult.objects.filter(exam=exam, student=student).first()
    lines = [
        f"Examination: {exam.name}",
        f"Student: {student.user.get_full_name()} ({student.admission_number})",
        f"Class: {student.current_class.name} - {student.section.name}",
        "-" * 70,
    ]
    for m in marks:
        lines.append(
            f"{m.schedule.subject.name}: Theory {m.theory_marks} | Practical {m.practical_marks} | Internal {m.internal_marks} | Total {m.total_obtained}/{m.schedule.max_total_marks}"
        )
    if result:
        lines.extend([
            "-" * 70,
            f"Grand Total: {result.total_marks_obtained} / {result.total_max_marks}",
            f"Percentage: {result.percentage}% | Grade: {result.grade} | Rank: {result.rank or '-'}",
            f"Result Status: {'PASSED' if result.is_passed else 'NEEDS IMPROVEMENT'}",
        ])
    return render_simple_pdf(f"report_card_{student.admission_number}.pdf", "AURELIA INTERNATIONAL ACADEMY - REPORT CARD", lines)
