from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel


class SalaryStructure(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="salary_structure")
    basic_salary = models.DecimalField(max_digits=10, decimal_places=2)
    hra_allowance = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    transport_allowance = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    other_allowances = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    pf_deduction = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    tax_deduction = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    bank_account_number = models.CharField(max_length=40, blank=True)
    ifsc_code = models.CharField(max_length=20, blank=True)

    @property
    def gross_salary(self) -> Decimal:
        return self.basic_salary + self.hra_allowance + self.transport_allowance + self.other_allowances

    @property
    def total_deductions(self) -> Decimal:
        return self.pf_deduction + self.tax_deduction

    @property
    def net_salary(self) -> Decimal:
        return max(Decimal("0.00"), self.gross_salary - self.total_deductions)


class PayrollRecord(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PAID = "PAID", "Paid"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payroll_records")
    month = models.PositiveIntegerField()  # 1-12
    year = models.PositiveIntegerField()
    gross_salary = models.DecimalField(max_digits=10, decimal_places=2)
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2)
    net_salary = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    paid_on = models.DateField(null=True, blank=True)
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        unique_together = ("user", "month", "year")
        ordering = ["-year", "-month"]
