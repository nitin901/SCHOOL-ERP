from django.urls import path
from . import views

app_name = "examinations"

urlpatterns = [
    path("", views.exam_list, name="exam_list"),
    path("<int:pk>/", views.exam_detail, name="exam_detail"),
    path("schedule/<int:schedule_id>/marks/", views.marks_entry, name="marks_entry"),
    path("<int:pk>/publish/", views.publish_results, name="publish_results"),
    path("<int:exam_id>/report-card/<int:student_id>/", views.report_card_pdf, name="report_card_pdf"),
]
