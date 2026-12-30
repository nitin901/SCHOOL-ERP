from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from .models import Announcement, Circular


@login_required
def announcement_list(request):
    if request.method == "POST":
        if not request.user.is_admin_role:
            raise PermissionDenied()
        Announcement.objects.create(
            title=request.POST["title"],
            message=request.POST["message"],
            target_role=request.POST.get("target_role", "ALL"),
            published_by=request.user,
        )
        messages.success(request, "Announcement published.")
        return redirect("notifications:announcement_list")

    return render(
        request,
        "erp/notifications/announcement_list.html",
        {
            "announcements": Announcement.objects.select_related("published_by").all(),
            "circulars": Circular.objects.all()[:20],
        },
    )
