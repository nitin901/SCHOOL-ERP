from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from apps.accounts.models import UserRole
from apps.academics.models import Section, Subject
from apps.teachers.models import TeacherProfile
from .models import Assignment, Homework, StudyMaterial


@login_required
def homework_list(request):
    if request.method == "POST":
        if not (request.user.is_admin_role or request.user.role == UserRole.TEACHER):
            raise PermissionDenied()
        teacher = TeacherProfile.objects.filter(user=request.user).first()
        Homework.objects.create(
            section_id=request.POST["section"],
            subject_id=request.POST["subject"],
            teacher=teacher,
            title=request.POST["title"],
            description=request.POST["description"],
            due_date=request.POST["due_date"],
        )
        messages.success(request, "Homework assigned successfully.")
        return redirect("homework:homework_list")

    return render(
        request,
        "erp/homework/homework_list.html",
        {
            "homeworks": Homework.objects.select_related("section__school_class", "subject", "teacher__user")[:30],
            "assignments": Assignment.objects.select_related("section", "subject")[:15],
            "materials": StudyMaterial.objects.select_related("school_class", "subject")[:15],
            "sections": Section.objects.select_related("school_class").all(),
            "subjects": Subject.objects.all(),
        },
    )
