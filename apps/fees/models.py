from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_document_file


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


class FeeHead(TimeStampedModel):
    """Configurable school fee heads (Tuition, Admission, Lab, Transport, etc.)."""

    class HeadType(models.TextChoices):
        ADMISSION = "ADMISSION", "Admission Fee"
        REGISTRATION = "REGISTRATION", "Registration Fee"
        TUITION = "TUITION", "Tuition Fee"
        ANNUAL = "ANNUAL", "Annual Charges"
        DEVELOPMENT = "DEVELOPMENT", "Development Fee"
        EXAMINATION = "EXAMINATION", "Examination Fee"
        COMPUTER = "COMPUTER", "Computer Fee"
        LABORATORY = "LABORATORY", "Laboratory Fee"
        LIBRARY = "LIBRARY", "Library Fee"
        SPORTS = "SPORTS", "Sports Fee"
        TRANSPORT = "TRANSPORT", "Transport Fee"
        HOSTEL = "HOSTEL", "Hostel Fee"
        SMART_CLASS = "SMART_CLASS", "Smart Class Fee"
        ACTIVITY = "ACTIVITY", "Activity Fee"
        MISCELLANEOUS = "MISCELLANEOUS", "Miscellaneous Fee"

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=32, unique=True, db_index=True)
    head_type = models.CharField(max_length=24, choices=HeadType.choices, default=HeadType.TUITION)
    is_active = models.BooleanField(default=True, db_index=True)
    is_refundable = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"

    @property
    def has_financial_transactions(self) -> bool:
        return self.student_charges.exists() or self.structure_items.exists()


class FeeGroup(TimeStampedModel):
    """Logical grouping of fee structures (e.g., Day Scholar, Transport, Hostel)."""

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=32, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class LateFeeRule(TimeStampedModel):
    """Configurable late fee calculation rule with grace period and max cap."""

    class RuleType(models.TextChoices):
        FIXED = "FIXED", "Fixed Late Fee"
        DAILY = "DAILY", "Daily Late Fee"
        MONTHLY = "MONTHLY", "Monthly Late Fee"

    name = models.CharField(max_length=120, unique=True)
    rule_type = models.CharField(max_length=16, choices=RuleType.choices, default=RuleType.DAILY)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    grace_period_days = models.PositiveIntegerField(default=5)
    max_late_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1000.00"))
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.get_rule_type_display()}: ₹{self.amount})"

    def compute_penalty(self, due_date, as_of_date=None) -> Decimal:
        ref = as_of_date or timezone.localdate()
        overdue_days = (ref - due_date).days - self.grace_period_days
        if overdue_days <= 0 or not self.is_active:
            return Decimal("0.00")
        if self.rule_type == self.RuleType.FIXED:
            raw = self.amount
        elif self.rule_type == self.RuleType.DAILY:
            raw = self.amount * Decimal(overdue_days)
        else:
            months = max(1, (overdue_days + 29) // 30)
            raw = self.amount * Decimal(months)
        if self.max_late_fee > Decimal("0.00"):
            return min(raw, self.max_late_fee)
        return raw


class FeeStructure(TimeStampedModel):
    class Frequency(models.TextChoices):
        ONE_TIME = "ONE_TIME", "One Time"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        HALF_YEARLY = "HALF_YEARLY", "Half-Yearly"
        ANNUAL = "ANNUAL", "Annual"
        CUSTOM = "CUSTOM", "Custom"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft (Pending Review)"
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    session = models.ForeignKey("academics.AcademicSession", on_delete=models.CASCADE, related_name="fee_structures")
    school_class = models.ForeignKey("academics.SchoolClass", on_delete=models.CASCADE, related_name="fee_structures")
    section = models.ForeignKey("academics.Section", on_delete=models.SET_NULL, null=True, blank=True, related_name="fee_structures")
    student_category = models.CharField(max_length=20, default="ALL", db_index=True)
    fee_group = models.ForeignKey(FeeGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name="fee_structures")
    category = models.ForeignKey(FeeCategory, on_delete=models.CASCADE, related_name="structures", null=True, blank=True)

    name = models.CharField(max_length=160, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    frequency = models.CharField(max_length=20, choices=Frequency.choices, default=Frequency.QUARTERLY)
    applicable_from = models.DateField(null=True, blank=True)
    applicable_to = models.DateField(null=True, blank=True)
    due_day = models.PositiveIntegerField(default=10)
    late_fee_per_day = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    late_fee_rule = models.ForeignKey(LateFeeRule, on_delete=models.SET_NULL, null=True, blank=True, related_name="fee_structures")

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    copied_from = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="copied_versions")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["session", "school_class__numeric_order", "name"]
        indexes = [
            models.Index(fields=["session", "school_class", "status"]),
        ]

    @property
    def total_heads_amount(self) -> Decimal:
        items_total = sum((item.amount for item in self.items.all()), Decimal("0.00"))
        return items_total if items_total > Decimal("0.00") else self.amount

    def recalculate_total(self):
        total = sum((item.amount for item in self.items.all()), Decimal("0.00"))
        if total > Decimal("0.00"):
            self.amount = total
            self.save(update_fields=["amount", "updated_at"])

    def __str__(self):
        label = self.name or (self.category.name if self.category else "Class Fee Structure")
        return f"{self.school_class.name} ({self.session.name}) - {label}: ₹{self.amount}"


class FeeStructureItem(TimeStampedModel):
    """Individual fee head line items within a FeeStructure."""

    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.CASCADE, related_name="items")
    fee_head = models.ForeignKey(FeeHead, on_delete=models.PROTECT, related_name="structure_items")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_optional = models.BooleanField(default=False)

    class Meta:
        unique_together = ("fee_structure", "fee_head")
        ordering = ["fee_head__name"]

    def __str__(self):
        return f"{self.fee_structure.school_class.name} | {self.fee_head.name}: ₹{self.amount}"


class FeeInstallment(TimeStampedModel):
    """Configurable installment schedule for a FeeStructure."""

    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.CASCADE, related_name="installments")
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.CASCADE, related_name="fee_installments")
    school_class = models.ForeignKey("academics.SchoolClass", on_delete=models.CASCADE, related_name="fee_installments")
    name = models.CharField(max_length=100)  # e.g., "Quarter 1 (Apr-Jun)"
    installment_number = models.PositiveIntegerField(default=1)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField(db_index=True)
    late_fee_rule = models.ForeignKey(LateFeeRule, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["due_date", "installment_number"]
        unique_together = ("fee_structure", "installment_number")

    def __str__(self):
        return f"{self.school_class.name} - {self.name} (Due {self.due_date}): ₹{self.amount}"


class FeeDiscount(TimeStampedModel):
    name = models.CharField(max_length=100)
    discount_type = models.CharField(max_length=16, choices=[("PERCENT", "Percentage"), ("FIXED", "Fixed Amount")], default="PERCENT")
    value = models.DecimalField(max_digits=10, decimal_places=2)
    is_scholarship = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} ({self.value}{'%' if self.discount_type == 'PERCENT' else ' INR'})"


class StudentFeeAllocation(TimeStampedModel):
    """Links a student to a FeeStructure with an immutable historical snapshot."""

    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="fee_allocations")
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="student_allocations")
    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.PROTECT, related_name="student_allocations")
    structure_snapshot = models.JSONField(default=dict)
    total_assigned = models.DecimalField(max_digits=12, decimal_places=2)
    allocated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("student", "session", "fee_structure")

    def __str__(self):
        return f"{self.student.admission_number} -> {self.fee_structure} (₹{self.total_assigned})"


class StudentFeeLedger(TimeStampedModel):
    """Per-student, per-session consolidated fee ledger."""

    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="fee_ledgers")
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="student_ledgers")
    allocation = models.ForeignKey(StudentFeeAllocation, on_delete=models.SET_NULL, null=True, blank=True, related_name="ledgers")

    total_assigned = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_late_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_discount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_paid = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_refunded = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_adjusted = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    credit_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        unique_together = ("student", "session")
        indexes = [
            models.Index(fields=["session", "student"]),
        ]

    @property
    def outstanding_amount(self) -> Decimal:
        """Outstanding = Total Assigned + Late Fees - Discounts - Confirmed Payments - Approved Adjustments + Refunds."""
        raw = (
            self.total_assigned
            + self.total_late_fee
            - self.total_discount
            - (self.total_paid - self.total_refunded)
            - self.total_adjusted
        )
        return max(Decimal("0.00"), raw)

    def recalculate_from_charges(self):
        charges = self.charges.all()
        self.total_assigned = sum((c.amount for c in charges), Decimal("0.00"))
        self.total_late_fee = sum((c.late_fee_amount for c in charges if not c.late_fee_waived), Decimal("0.00"))
        self.total_discount = sum((c.discount_amount for c in charges), Decimal("0.00"))
        self.total_paid = sum((c.paid_amount for c in charges), Decimal("0.00"))
        self.save(update_fields=["total_assigned", "total_late_fee", "total_discount", "total_paid", "updated_at"])

    def __str__(self):
        return f"Ledger: {self.student.admission_number} ({self.session.name}) | Out: ₹{self.outstanding_amount}"


class StudentFeeCharge(TimeStampedModel):
    """Individual installment or fee head obligation on a student's ledger."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PARTIAL = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        WAIVED = "WAIVED", "Waived"

    ledger = models.ForeignKey(StudentFeeLedger, on_delete=models.CASCADE, related_name="charges")
    installment = models.ForeignKey(FeeInstallment, on_delete=models.SET_NULL, null=True, blank=True, related_name="student_charges")
    fee_head = models.ForeignKey(FeeHead, on_delete=models.PROTECT, null=True, blank=True, related_name="student_charges")
    title = models.CharField(max_length=160)
    due_date = models.DateField(db_index=True)

    amount = models.DecimalField(max_digits=12, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    late_fee_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    late_fee_applied = models.BooleanField(default=False)
    late_fee_waived = models.BooleanField(default=False)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)

    class Meta:
        ordering = ["due_date", "id"]
        indexes = [
            models.Index(fields=["ledger", "status", "due_date"]),
        ]

    @property
    def effective_late_fee(self) -> Decimal:
        return Decimal("0.00") if self.late_fee_waived else self.late_fee_amount

    @property
    def net_payable(self) -> Decimal:
        return max(Decimal("0.00"), self.amount - self.discount_amount + self.effective_late_fee)

    @property
    def balance_due(self) -> Decimal:
        return max(Decimal("0.00"), self.net_payable - self.paid_amount)

    def update_status(self):
        if self.status == self.Status.WAIVED:
            return
        if self.balance_due <= Decimal("0.00"):
            self.status = self.Status.PAID
        elif self.paid_amount > Decimal("0.00"):
            self.status = self.Status.PARTIAL
        elif self.due_date < timezone.localdate():
            self.status = self.Status.OVERDUE
        else:
            self.status = self.Status.PENDING
        self.save(update_fields=["status", "updated_at"])

    def __str__(self):
        return f"{self.ledger.student.admission_number} | {self.title} | Bal: ₹{self.balance_due}"


class StudentDiscount(TimeStampedModel):
    """Student-specific discount/concession with approval workflow."""

    class Category(models.TextChoices):
        SIBLING = "SIBLING", "Sibling Discount"
        STAFF_WARD = "STAFF_WARD", "Staff Ward Discount"
        MERIT = "MERIT", "Merit Scholarship"
        FINANCIAL_AID = "FINANCIAL_AID", "Financial Assistance"
        SPECIAL = "SPECIAL", "Special Concession"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="discounts")
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="student_discounts")
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.SIBLING)
    discount_type = models.CharField(max_length=16, choices=[("PERCENT", "Percentage"), ("FIXED", "Fixed Amount")], default="PERCENT")
    value = models.DecimalField(max_digits=10, decimal_places=2)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    reason = models.TextField()
    supporting_document = models.FileField(upload_to="fees/discounts/%Y/", blank=True, null=True, validators=[validate_document_file])
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_discounts")
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student.admission_number} - {self.get_category_display()} ({self.status})"


class Scholarship(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    name = models.CharField(max_length=150)
    code = models.CharField(max_length=32, unique=True)
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="scholarships")
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="scholarships")
    is_percentage = models.BooleanField(default=True)
    value = models.DecimalField(max_digits=10, decimal_places=2)
    criteria = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.student.admission_number})"


class FeeAuditLog(models.Model):
    """Immutable audit log for all fee structures, allocations, discounts, late fee waivers, and payments."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    student = models.ForeignKey("students.Student", on_delete=models.SET_NULL, null=True, blank=True, related_name="fee_audit_logs")
    action = models.CharField(max_length=48, db_index=True)
    module = models.CharField(max_length=64, default="fees")
    reference_id = models.CharField(max_length=64, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    reason = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class StudentFee(TimeStampedModel):
    """Legacy/unified invoice model kept for full backward compatibility."""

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
