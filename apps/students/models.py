from django.conf import settings
from django.db import models
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.core.validators import validate_document_file, validate_image_file


class Student(SoftDeleteModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        TRANSFERRED = "TRANSFERRED", "Transferred"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"
        ALUMNI = "ALUMNI", "Alumni"

    class StudentCategory(models.TextChoices):
        GENERAL = "GENERAL", "General"
        SIBLING = "SIBLING", "Sibling"
        STAFF_WARD = "STAFF_WARD", "Staff Ward"
        SCHOLARSHIP = "SCHOLARSHIP", "Scholarship"
        RTE = "RTE", "RTE / EWS"
        HOSTEL = "HOSTEL", "Hostel"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    parent = models.ForeignKey(
        "parents.ParentProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    admission_number = models.CharField(max_length=32, unique=True, db_index=True)
    roll_number = models.CharField(max_length=20, blank=True)
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="students")
    current_class = models.ForeignKey("academics.SchoolClass", on_delete=models.PROTECT, related_name="students")
    section = models.ForeignKey("academics.Section", on_delete=models.PROTECT, related_name="students")

    date_of_birth = models.DateField()
    gender = models.CharField(max_length=16, choices=[("MALE", "Male"), ("FEMALE", "Female"), ("OTHER", "Other")])
    blood_group = models.CharField(max_length=8, blank=True)
    nationality = models.CharField(max_length=60, default="Indian")
    address = models.TextField()
    photo = models.ImageField(upload_to="students/photos/%Y/", blank=True, null=True, validators=[validate_image_file])
    admission_date = models.DateField()
    student_category = models.CharField(
        max_length=20,
        choices=StudentCategory.choices,
        default=StudentCategory.GENERAL,
        db_index=True,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)

    class Meta:
        ordering = ["current_class__numeric_order", "section__name", "roll_number", "admission_number"]
        indexes = [
            models.Index(fields=["current_class", "section", "status"]),
        ]

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.admission_number})"


class StudentDocument(TimeStampedModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=120)
    document_type = models.CharField(
        max_length=32,
        choices=[
            ("BIRTH_CERT", "Birth Certificate"),
            ("TRANSFER_CERT", "Transfer Certificate"),
            ("ID_PROOF", "ID Proof"),
            ("MARKSHEET", "Previous Marksheet"),
            ("OTHER", "Other"),
        ],
    )
    file = models.FileField(upload_to="students/documents/%Y/", validators=[validate_document_file])
    verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.student.admission_number} - {self.title}"


class StudentPromotion(TimeStampedModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="promotions")
    from_session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="+")
    to_session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="+")
    from_class = models.ForeignKey("academics.SchoolClass", on_delete=models.PROTECT, related_name="+")
    to_class = models.ForeignKey("academics.SchoolClass", on_delete=models.PROTECT, related_name="+")
    to_section = models.ForeignKey("academics.Section", on_delete=models.PROTECT, related_name="+")
    promoted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    remarks = models.CharField(max_length=255, blank=True)


class StudentTransfer(TimeStampedModel):
    class TransferType(models.TextChoices):
        TRANSFER = "TRANSFER", "Transfer Certificate"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="transfers")
    transfer_type = models.CharField(max_length=16, choices=TransferType.choices)
    effective_date = models.DateField()
    reason = models.TextField()
    tc_number = models.CharField(max_length=40, unique=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
