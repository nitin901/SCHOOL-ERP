from django.urls import path
from . import views

app_name = "library"

urlpatterns = [
    path("", views.book_list, name="book_list"),
    path("issue/", views.issue_book, name="issue_book"),
    path("return/<int:issue_id>/", views.return_book, name="return_book"),
]
