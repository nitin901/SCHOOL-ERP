from django.urls import path
from . import views

app_name = "attendance"

urlpatterns = [
    path("", views.attendance_overview, name="attendance_overview"),
    path("mark/<int:section_id>/", views.mark_attendance, name="mark_attendance"),
]
