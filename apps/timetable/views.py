from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from apps.academics.models import Section
from .models import TimetableEntry


@login_required
def timetable_view(request):
    section_id = request.GET.get("section")
    sections = Section.objects.select_related("school_class").all()
    entries = TimetableEntry.objects.select_related("section__school_class", "time_slot", "subject", "teacher__user")
    if section_id:
        entries = entries.filter(section_id=section_id)
    return render(request, "erp/timetable/timetable.html", {"entries": entries, "sections": sections, "selected_section": section_id})
