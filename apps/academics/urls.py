from django.urls import path
from . import views

app_name = "academics"

urlpatterns = [
    path("", views.session_overview, name="session_overview"),
]
