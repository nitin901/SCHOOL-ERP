from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel


class AttendanceStatus(models.TextChoices):
    PRESENT = "PRESENT", "Present"
    ABSENT = "ABSENT", "Absent"
    LATE = "LATE", "Late"
    HALF_DAY = "HALF_DAY", "Half Day"


class StudentAttendance(TimeStampedModel):
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="attendance_records")
    section = models.ForeignKey("academics.Section", on_delete=models.CASCADE, related_name="student_attendance")
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=16, choices=AttendanceStatus.choices, default=AttendanceStatus.PRESENT)
    remarks = models.CharField(max_length=255, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    class Meta:
        unique_together = ("student", "date")
        ordering = ["-date", "student__roll_number"]
        indexes = [
            models.Index(fields=["section", "date"]),
            models.Index(fields=["student", "status"]),
        ]

    def __str__(self):
        return f"{self.student.admission_number} - {self.date}: {self.status}"


class StaffAttendance(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_attendance")
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=16, choices=AttendanceStatus.choices, default=AttendanceStatus.PRESENT)
    check_in_time = models.TimeField(null=True, blank=True)
    check_out_time = models.TimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="marked_staff_attendance")

    class Meta:
        unique_together = ("user", "date")
        ordering = ["-date"]
