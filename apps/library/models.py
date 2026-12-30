from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.models import SoftDeleteModel, TimeStampedModel


class BookCategory(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Book Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Book(SoftDeleteModel):
    category = models.ForeignKey(BookCategory, on_delete=models.SET_NULL, null=True, related_name="books")
    title = models.CharField(max_length=250, db_index=True)
    author = models.CharField(max_length=200, db_index=True)
    isbn = models.CharField(max_length=32, unique=True, db_index=True)
    publisher = models.CharField(max_length=150, blank=True)
    edition = models.CharField(max_length=40, blank=True)
    shelf_location = models.CharField(max_length=50, blank=True)
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return f"{self.title} ({self.isbn})"


class BookIssue(TimeStampedModel):
    class Status(models.TextChoices):
        ISSUED = "ISSUED", "Issued"
        RETURNED = "RETURNED", "Returned"
        LOST = "LOST", "Lost"

    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="issues")
    borrower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="book_issues")
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(db_index=True)
    return_date = models.DateField(null=True, blank=True)
    fine_amount = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    fine_paid = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED, db_index=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-issue_date"]

    def calculate_fine(self, per_day_fine: Decimal = Decimal("5.00")) -> Decimal:
        ref_date = self.return_date or timezone.localdate()
        if ref_date > self.due_date:
            overdue_days = (ref_date - self.due_date).days
            return Decimal(overdue_days) * per_day_fine
        return Decimal("0.00")
