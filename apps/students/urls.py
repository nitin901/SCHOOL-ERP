from django.urls import path
from . import views

app_name = "students"

urlpatterns = [
    path("", views.student_list, name="student_list"),
    path("create/", views.student_create, name="student_create"),
    path("export/excel/", views.student_export_excel, name="student_export_excel"),
    path("<int:pk>/", views.student_detail, name="student_detail"),
    path("<int:pk>/id-card/", views.student_id_card_pdf, name="student_id_card_pdf"),
    path("<int:pk>/transfer/", views.issue_transfer_certificate, name="issue_tc"),
]
