from decimal import Decimal
from django.db import models
from apps.core.models import TimeStampedModel


class FeeCategory(TimeStampedModel):
    class CategoryType(models.TextChoices):
        ADMISSION = "ADMISSION", "Admission Fee"
        TUITION = "TUITION", "Tuition Fee"
        EXAMINATION = "EXAMINATION", "Examination Fee"
        TRANSPORT = "TRANSPORT", "Transport Fee"
        LIBRARY = "LIBRARY", "Library Fee"
        ANNUAL = "ANNUAL", "Annual Charges"
        OTHER = "OTHER", "Other"

    name = models.CharField(max_length=100, unique=True)
    category_type = models.CharField(max_length=20, choices=CategoryType.choices, default=CategoryType.TUITION)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Fee Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class FeeStructure(TimeStampedModel):
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.CASCADE, related_name="fee_structures")
    school_class = models.ForeignKey("academics.SchoolClass", on_delete=models.CASCADE, related_name="fee_structures")
    category = models.ForeignKey(FeeCategory, on_delete=models.CASCADE, related_name="structures")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    frequency = models.CharField(
        max_length=20,
        choices=[("ONE_TIME", "One Time"), ("MONTHLY", "Monthly"), ("QUARTERLY", "Quarterly"), ("ANNUAL", "Annual")],
        default="QUARTERLY",
    )
    due_day = models.PositiveIntegerField(default=10)
    late_fee_per_day = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        unique_together = ("session", "school_class", "category", "frequency")

    def __str__(self):
        return f"{self.school_class.name} - {self.category.name}: ₹{self.amount}"


class FeeDiscount(TimeStampedModel):
    name = models.CharField(max_length=100)  # e.g., Merit Scholarship, Sibling Discount
    discount_type = models.CharField(max_length=16, choices=[("PERCENT", "Percentage"), ("FIXED", "Fixed Amount")], default="PERCENT")
    value = models.DecimalField(max_digits=10, decimal_places=2)
    is_scholarship = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} ({self.value}{'%' if self.discount_type == 'PERCENT' else ' INR'})"


class StudentFee(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PARTIAL = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        WAIVED = "WAIVED", "Waived"

    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="fee_invoices")
    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.PROTECT, related_name="student_fees")
    installment_label = models.CharField(max_length=80, default="Term 1")
    due_date = models.DateField(db_index=True)

    base_amount = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.ForeignKey(FeeDiscount, on_delete=models.SET_NULL, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    late_fee_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)

    class Meta:
        ordering = ["-due_date"]
        indexes = [
            models.Index(fields=["student", "status"]),
        ]

    @property
    def net_payable(self) -> Decimal:
        return max(Decimal("0.00"), self.base_amount - self.discount_amount + self.late_fee_amount)

    @property
    def balance_due(self) -> Decimal:
        return max(Decimal("0.00"), self.net_payable - self.paid_amount)

    def update_status(self):
        if self.balance_due <= Decimal("0.00"):
            self.status = self.Status.PAID
        elif self.paid_amount > Decimal("0.00"):
            self.status = self.Status.PARTIAL
        else:
            self.status = self.Status.PENDING
        self.save(update_fields=["status", "updated_at"])

    def __str__(self):
        return f"{self.student.admission_number} | {self.installment_label} | Due: ₹{self.balance_due}"
