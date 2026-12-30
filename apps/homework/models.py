from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_document_file


class Homework(TimeStampedModel):
    section = models.ForeignKey("academics.Section", on_delete=models.CASCADE, related_name="homeworks")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="homeworks")
    teacher = models.ForeignKey("teachers.TeacherProfile", on_delete=models.SET_NULL, null=True, related_name="homeworks")
    title = models.CharField(max_length=200)
    description = models.TextField()
    assigned_date = models.DateField(auto_now_add=True)
    due_date = models.DateField(db_index=True)
    attachment = models.FileField(upload_to="homework/%Y/%m/", blank=True, null=True, validators=[validate_document_file])

    class Meta:
        ordering = ["-due_date", "-created_at"]

    def __str__(self):
        return f"{self.title} ({self.section})"


class Assignment(TimeStampedModel):
    section = models.ForeignKey("academics.Section", on_delete=models.CASCADE, related_name="assignments")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="assignments")
    teacher = models.ForeignKey("teachers.TeacherProfile", on_delete=models.SET_NULL, null=True, related_name="assignments")
    title = models.CharField(max_length=200)
    instructions = models.TextField()
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=100)
    due_date = models.DateTimeField(db_index=True)
    attachment = models.FileField(upload_to="assignments/%Y/%m/", blank=True, null=True, validators=[validate_document_file])

    class Meta:
        ordering = ["-due_date"]


class AssignmentSubmission(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        CHECKED = "CHECKED", "Checked"
        RETURNED = "RETURNED", "Returned"

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="assignment_submissions")
    submission_text = models.TextField(blank=True)
    file = models.FileField(upload_to="assignments/submissions/%Y/%m/", blank=True, null=True, validators=[validate_document_file])
    marks_obtained = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)

    class Meta:
        unique_together = ("assignment", "student")


class StudyMaterial(TimeStampedModel):
    school_class = models.ForeignKey("academics.SchoolClass", on_delete=models.CASCADE, related_name="study_materials")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="study_materials")
    uploaded_by = models.ForeignKey("teachers.TeacherProfile", on_delete=models.SET_NULL, null=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to="study_materials/%Y/%m/", validators=[validate_document_file])

    class Meta:
        ordering = ["-created_at"]
