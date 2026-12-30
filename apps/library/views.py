from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.models import User, UserRole
from .models import Book, BookIssue


def _can_manage_library(user):
    return user.is_admin_role or user.role == UserRole.LIBRARIAN


@login_required
def book_list(request):
    books = Book.objects.select_related("category").all()
    issues = BookIssue.objects.select_related("book", "borrower").all()[:40]
    borrowers = User.objects.filter(is_active=True)[:100] if _can_manage_library(request.user) else []
    return render(request, "erp/library/book_list.html", {"books": books, "issues": issues, "borrowers": borrowers})


@login_required
@require_POST
@transaction.atomic
def issue_book(request):
    if not _can_manage_library(request.user):
        raise PermissionDenied()
    book = get_object_or_404(Book, pk=request.POST.get("book_id"))
    if book.available_copies < 1:
        messages.error(request, "No available copies to issue.")
        return redirect("library:book_list")
    borrower = get_object_or_404(User, pk=request.POST.get("borrower_id"))
    BookIssue.objects.create(
        book=book,
        borrower=borrower,
        due_date=timezone.localdate() + timedelta(days=14),
        issued_by=request.user,
    )
    book.available_copies -= 1
    book.save(update_fields=["available_copies"])
    messages.success(request, f"Issued '{book.title}' to {borrower.get_full_name()}.")
    return redirect("library:book_list")


@login_required
@require_POST
@transaction.atomic
def return_book(request, issue_id):
    if not _can_manage_library(request.user):
        raise PermissionDenied()
    issue = get_object_or_404(BookIssue, pk=issue_id)
    if issue.status == BookIssue.Status.ISSUED:
        issue.return_date = timezone.localdate()
        issue.fine_amount = issue.calculate_fine()
        issue.status = BookIssue.Status.RETURNED
        issue.save()
        issue.book.available_copies += 1
        issue.book.save(update_fields=["available_copies"])
        messages.success(request, f"Returned '{issue.book.title}'. Fine: ₹{issue.fine_amount}")
    return redirect("library:book_list")
