from django.db import models
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.core.validators import validate_document_file


class AcademicSession(TimeStampedModel):
    name = models.CharField(max_length=50, unique=True)  # e.g. "2026-2027"
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.is_current:
            AcademicSession.objects.exclude(pk=self.pk).filter(is_current=True).update(is_current=False)
        super().save(*args, **kwargs)


class SchoolClass(SoftDeleteModel):
    name = models.CharField(max_length=60, unique=True)  # e.g. "Grade 10"
    numeric_order = models.PositiveIntegerField(default=1, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["numeric_order", "name"]
        verbose_name = "Class"
        verbose_name_plural = "Classes"

    def __str__(self):
        return self.name


class Section(SoftDeleteModel):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="sections")
    name = models.CharField(max_length=20)  # e.g. "A", "B"
    capacity = models.PositiveIntegerField(default=40)
    room_number = models.CharField(max_length=30, blank=True)

    class Meta:
        unique_together = ("school_class", "name")
        ordering = ["school_class__numeric_order", "name"]

    def __str__(self):
        return f"{self.school_class.name} - {self.name}"


class Subject(SoftDeleteModel):
    class SubjectType(models.TextChoices):
        THEORY = "THEORY", "Theory"
        PRACTICAL = "PRACTICAL", "Practical"
        BOTH = "BOTH", "Theory & Practical"

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    subject_type = models.CharField(max_length=16, choices=SubjectType.choices, default=SubjectType.BOTH)
    school_classes = models.ManyToManyField(SchoolClass, related_name="subjects", blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Syllabus(TimeStampedModel):
    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, related_name="syllabi")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="syllabi")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="syllabi")
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True)
    document = models.FileField(upload_to="academics/syllabus/%Y/", blank=True, null=True, validators=[validate_document_file])

    class Meta:
        unique_together = ("session", "school_class", "subject")
        verbose_name_plural = "Syllabi"

    def __str__(self):
        return f"{self.school_class.name} - {self.subject.name} ({self.session.name})"


class LessonPlan(TimeStampedModel):
    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, related_name="lesson_plans")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="lesson_plans")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="lesson_plans")
    teacher = models.ForeignKey("teachers.TeacherProfile", on_delete=models.SET_NULL, null=True, related_name="lesson_plans")
    topic = models.CharField(max_length=200)
    objectives = models.TextField()
    planned_date = models.DateField()
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-planned_date"]

    def __str__(self):
        return f"{self.topic} ({self.section})"


class AcademicCalendarEvent(TimeStampedModel):
    class EventType(models.TextChoices):
        HOLIDAY = "HOLIDAY", "Holiday"
        EXAM = "EXAM", "Examination"
        EVENT = "EVENT", "School Event"
        VACATION = "VACATION", "Vacation"

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, related_name="calendar_events")
    title = models.CharField(max_length=200)
    event_type = models.CharField(max_length=20, choices=EventType.choices, default=EventType.EVENT)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField()
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["start_date"]

    def __str__(self):
        return f"{self.title} ({self.start_date})"
