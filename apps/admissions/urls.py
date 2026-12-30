from django.urls import path
from . import views

app_name = "admissions"

urlpatterns = [
    path("", views.application_list, name="application_list"),
    path("<int:pk>/enroll/", views.enroll_application, name="enroll_application"),
]
