from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.accounts.models import UserRole
from apps.academics.models import Section
from apps.notifications.models import Notification
from apps.students.models import Student
from .models import AttendanceStatus, StudentAttendance


@login_required
def attendance_overview(request):
    sections = Section.objects.select_related("school_class").all()
    today = timezone.localdate()
    recent = StudentAttendance.objects.select_related("student__user", "section__school_class").filter(date=today)[:50]
    return render(request, "erp/attendance/attendance_overview.html", {"sections": sections, "recent": recent, "today": today})


@login_required
def mark_attendance(request, section_id):
    if not (request.user.is_admin_role or request.user.role == UserRole.TEACHER):
        raise PermissionDenied()
    section = get_object_or_404(Section.objects.select_related("school_class"), pk=section_id)
    students = Student.objects.filter(section=section, status=Student.Status.ACTIVE).select_related("user", "parent__user")
    today = timezone.localdate()

    if request.method == "POST":
        for st in students:
            status_val = request.POST.get(f"status_{st.pk}", AttendanceStatus.PRESENT)
            StudentAttendance.objects.update_or_create(
                student=st,
                date=today,
                defaults={"section": section, "status": status_val, "marked_by": request.user},
            )
            if status_val == AttendanceStatus.ABSENT and st.parent:
                Notification.objects.create(
                    recipient=st.parent.user,
                    title=f"Attendance Alert: {st.user.get_full_name()}",
                    message=f"{st.user.get_full_name()} was marked ABSENT on {today}.",
                    link_url="/erp/dashboard/parent/",
                )
        messages.success(request, f"Attendance saved for {section}.")
        return redirect("attendance:attendance_overview")

    existing = {
        a.student_id: a.status
        for a in StudentAttendance.objects.filter(section=section, date=today)
    }
    return render(
        request,
        "erp/attendance/mark_attendance.html",
        {"section": section, "students": students, "existing": existing, "statuses": AttendanceStatus.choices, "today": today},
    )
