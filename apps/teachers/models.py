from django.conf import settings
from django.db import models
from apps.core.models import SoftDeleteModel, TimeStampedModel


class Department(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class TeacherProfile(SoftDeleteModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
    )
    employee_id = models.CharField(max_length=32, unique=True, db_index=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="teachers")
    designation = models.CharField(max_length=100, default="Assistant Teacher")
    qualification = models.CharField(max_length=200)
    experience_years = models.PositiveIntegerField(default=0)
    joining_date = models.DateField()
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=16, choices=[("MALE", "Male"), ("FEMALE", "Female"), ("OTHER", "Other")], default="FEMALE")
    address = models.TextField(blank=True)
    class_teacher_of = models.OneToOneField(
        "academics.Section",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="class_teacher",
    )
    bio = models.TextField(blank=True)
    show_on_website = models.BooleanField(default=True)

    class Meta:
        ordering = ["employee_id"]

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.employee_id})"


class SubjectAllocation(TimeStampedModel):
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.CASCADE, related_name="subject_allocations")
    teacher = models.ForeignKey(TeacherProfile, on_delete=models.CASCADE, related_name="subject_allocations")
    section = models.ForeignKey("academics.Section", on_delete=models.CASCADE, related_name="subject_allocations")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="teacher_allocations")

    class Meta:
        unique_together = ("session", "section", "subject")

    def __str__(self):
        return f"{self.teacher.user.get_full_name()} -> {self.subject.name} ({self.section})"


class TeacherLeave(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    teacher = models.ForeignKey(TeacherProfile, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.CharField(max_length=32, choices=[("CASUAL", "Casual"), ("SICK", "Sick"), ("EARNED", "Earned")], default="CASUAL")
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_teacher_leaves")

    class Meta:
        ordering = ["-created_at"]
