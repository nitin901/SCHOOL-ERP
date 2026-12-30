from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.models import User, UserRole
from apps.academics.models import Section
from apps.core.utils import generate_code
from apps.parents.models import ParentProfile
from apps.students.models import Student
from .models import AdmissionApplication


@login_required
def application_list(request):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    apps_qs = AdmissionApplication.objects.select_related("session", "applying_for_class", "enrolled_student").all()
    return render(request, "erp/admissions/application_list.html", {"applications": apps_qs})


@login_required
@require_POST
@transaction.atomic
def enroll_application(request, pk):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    app_obj = get_object_or_404(AdmissionApplication, pk=pk)
    if app_obj.enrolled_student:
        messages.info(request, "Applicant is already enrolled.")
        return redirect("admissions:application_list")

    section = Section.objects.filter(school_class=app_obj.applying_for_class).first()
    if not section:
        section = Section.objects.create(school_class=app_obj.applying_for_class, name="A")

    # Create or reuse Parent User + Profile
    parent_user, p_created = User.objects.get_or_create(
        email=app_obj.parent_email,
        defaults={
            "username": app_obj.parent_email.split("@")[0],
            "first_name": app_obj.parent_name.split()[0],
            "last_name": " ".join(app_obj.parent_name.split()[1:]),
            "role": UserRole.PARENT,
            "phone": app_obj.parent_phone,
            "is_email_verified": True,
        },
    )
    if p_created:
        parent_user.set_password("Parent@2026!")
        parent_user.save()
    parent_profile, _ = ParentProfile.objects.get_or_create(
        user=parent_user,
        defaults={"father_name": app_obj.parent_name, "emergency_phone": app_obj.parent_phone, "address": app_obj.address},
    )

    adm_no = generate_code("AIA")
    student_email = f"{adm_no.lower()}@student.aureliaacademy.edu"
    student_user = User.objects.create_user(
        email=student_email,
        password="Student@2026!",
        first_name=app_obj.student_first_name,
        last_name=app_obj.student_last_name,
        role=UserRole.STUDENT,
        is_email_verified=True,
    )
    student = Student.objects.create(
        user=student_user,
        parent=parent_profile,
        admission_number=adm_no,
        session=app_obj.session,
        current_class=app_obj.applying_for_class,
        section=section,
        date_of_birth=app_obj.date_of_birth,
        gender=app_obj.gender,
        address=app_obj.address,
        admission_date=timezone.localdate(),
    )
    app_obj.status = AdmissionApplication.Status.ENROLLED
    app_obj.enrolled_student = student
    app_obj.reviewed_by = request.user
    app_obj.save()
    messages.success(request, f"Enrolled {student.user.get_full_name()} ({adm_no}) successfully!")
    return redirect("admissions:application_list")
