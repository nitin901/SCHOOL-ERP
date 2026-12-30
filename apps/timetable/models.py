from django.db import models
from apps.core.models import TimeStampedModel


class TimeSlot(TimeStampedModel):
    name = models.CharField(max_length=60)  # e.g., "Period 1"
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_break = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["order", "start_time"]

    def __str__(self):
        return f"{self.name} ({self.start_time:%H:%M}-{self.end_time:%H:%M})"


class TimetableEntry(TimeStampedModel):
    class DayOfWeek(models.IntegerChoices):
        MONDAY = 1, "Monday"
        TUESDAY = 2, "Tuesday"
        WEDNESDAY = 3, "Wednesday"
        THURSDAY = 4, "Thursday"
        FRIDAY = 5, "Friday"
        SATURDAY = 6, "Saturday"

    session = models.ForeignKey("academics.AcademicSession", on_delete=models.CASCADE, related_name="timetable_entries")
    section = models.ForeignKey("academics.Section", on_delete=models.CASCADE, related_name="timetable_entries")
    day_of_week = models.IntegerField(choices=DayOfWeek.choices, db_index=True)
    time_slot = models.ForeignKey(TimeSlot, on_delete=models.CASCADE, related_name="entries")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="timetable_entries")
    teacher = models.ForeignKey("teachers.TeacherProfile", on_delete=models.SET_NULL, null=True, related_name="timetable_entries")
    room_number = models.CharField(max_length=30, blank=True)

    class Meta:
        unique_together = ("session", "section", "day_of_week", "time_slot")
        ordering = ["day_of_week", "time_slot__order"]
        indexes = [
            models.Index(fields=["teacher", "day_of_week"]),
        ]

    def __str__(self):
        return f"{self.section} | {self.get_day_of_week_display()} {self.time_slot.name}: {self.subject.name}"
