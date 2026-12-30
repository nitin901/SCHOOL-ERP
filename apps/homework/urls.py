from django.urls import path
from . import views

app_name = "homework"

urlpatterns = [
    path("", views.homework_list, name="homework_list"),
]
