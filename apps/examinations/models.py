from decimal import Decimal
from django.db import models
from apps.core.models import TimeStampedModel


class GradeScale(TimeStampedModel):
    grade = models.CharField(max_length=8, unique=True)  # e.g., A+, A, B+
    min_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    max_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    grade_point = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.00"))
    remarks = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-min_percentage"]

    def __str__(self):
        return f"{self.grade} ({self.min_percentage}% - {self.max_percentage}%)"


class Exam(TimeStampedModel):
    class ExamType(models.TextChoices):
        UNIT_TEST = "UNIT_TEST", "Unit Test"
        MID_TERM = "MID_TERM", "Mid Term"
        FINAL = "FINAL", "Final Examination"
        PRACTICAL = "PRACTICAL", "Practical"

    session = models.ForeignKey("academics.AcademicSession", on_delete=models.CASCADE, related_name="exams")
    name = models.CharField(max_length=150)
    exam_type = models.CharField(max_length=20, choices=ExamType.choices, default=ExamType.MID_TERM)
    start_date = models.DateField()
    end_date = models.DateField()
    is_published = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.name} ({self.session.name})"


class ExamSchedule(TimeStampedModel):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="schedules")
    school_class = models.ForeignKey("academics.SchoolClass", on_delete=models.CASCADE, related_name="exam_schedules")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="exam_schedules")
    exam_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    room_number = models.CharField(max_length=30, blank=True)
    max_theory_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("70.00"))
    max_practical_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("20.00"))
    max_internal_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("10.00"))
    passing_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("33.00"))

    class Meta:
        unique_together = ("exam", "school_class", "subject")
        ordering = ["exam_date", "start_time"]

    @property
    def max_total_marks(self) -> Decimal:
        return self.max_theory_marks + self.max_practical_marks + self.max_internal_marks

    def __str__(self):
        return f"{self.exam.name} | {self.school_class.name} - {self.subject.name}"


class ExamMark(TimeStampedModel):
    schedule = models.ForeignKey(ExamSchedule, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="exam_marks")
    theory_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    practical_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    internal_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    is_absent = models.BooleanField(default=False)
    remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = ("schedule", "student")

    @property
    def total_obtained(self) -> Decimal:
        if self.is_absent:
            return Decimal("0.00")
        return self.theory_marks + self.practical_marks + self.internal_marks

    @property
    def is_passed(self) -> bool:
        return not self.is_absent and self.total_obtained >= self.schedule.passing_marks


class ExamResult(TimeStampedModel):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="results")
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="exam_results")
    total_marks_obtained = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    total_max_marks = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    grade = models.CharField(max_length=8, blank=True)
    rank = models.PositiveIntegerField(null=True, blank=True)
    is_passed = models.BooleanField(default=True)

    class Meta:
        unique_together = ("exam", "student")
        ordering = ["-percentage"]
