from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from .models import AcademicCalendarEvent, AcademicSession, LessonPlan, SchoolClass, Subject, Syllabus


@login_required
def session_overview(request):
    return render(
        request,
        "erp/academics/session_overview.html",
        {
            "sessions": AcademicSession.objects.all(),
            "classes": SchoolClass.objects.prefetch_related("sections").all(),
            "subjects": Subject.objects.all(),
            "syllabi": Syllabus.objects.select_related("school_class", "subject", "session")[:20],
            "lesson_plans": LessonPlan.objects.select_related("section", "subject", "teacher__user")[:15],
            "events": AcademicCalendarEvent.objects.all()[:15],
        },
    )
