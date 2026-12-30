from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.utils import generate_code
from apps.core.validators import validate_document_file, validate_image_file


class AdmissionApplication(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        ENROLLED = "ENROLLED", "Enrolled"

    application_number = models.CharField(max_length=32, unique=True, db_index=True, editable=False)
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="applications")
    applying_for_class = models.ForeignKey("academics.SchoolClass", on_delete=models.PROTECT, related_name="applications")

    student_first_name = models.CharField(max_length=100)
    student_last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=16, choices=[("MALE", "Male"), ("FEMALE", "Female"), ("OTHER", "Other")])
    previous_school = models.CharField(max_length=200, blank=True)

    parent_name = models.CharField(max_length=150)
    parent_email = models.EmailField()
    parent_phone = models.CharField(max_length=20)
    address = models.TextField()

    student_photo = models.ImageField(upload_to="admissions/photos/%Y/", blank=True, null=True, validators=[validate_image_file])
    birth_certificate = models.FileField(upload_to="admissions/docs/%Y/", blank=True, null=True, validators=[validate_document_file])

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    enrolled_student = models.OneToOneField("students.Student", on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.application_number:
            self.application_number = generate_code("ADM")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.application_number} - {self.student_first_name} {self.student_last_name}"
