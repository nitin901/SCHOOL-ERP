from django.urls import path
from . import views

app_name = "teachers"

urlpatterns = [
    path("", views.teacher_list, name="teacher_list"),
    path("leave/<int:pk>/<str:decision>/", views.leave_action, name="leave_action"),
]
