from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_document_file


class Announcement(TimeStampedModel):
    title = models.CharField(max_length=200)
    message = models.TextField()
    target_role = models.CharField(max_length=32, blank=True, default="ALL")  # ALL or specific UserRole
    is_pinned = models.BooleanField(default=False)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]

    def __str__(self):
        return self.title


class Notification(TimeStampedModel):
    class Channel(models.TextChoices):
        IN_APP = "IN_APP", "In-App"
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    message = models.TextField()
    channel = models.CharField(max_length=16, choices=Channel.choices, default=Channel.IN_APP)
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read"]),
        ]


class Circular(TimeStampedModel):
    reference_number = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    content = models.TextField()
    audience = models.CharField(max_length=50, default="Parents & Students")
    attachment = models.FileField(upload_to="circulars/%Y/", blank=True, null=True, validators=[validate_document_file])
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["-created_at"]
