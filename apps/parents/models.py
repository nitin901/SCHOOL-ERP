from django.conf import settings
from django.db import models
from apps.core.models import SoftDeleteModel


class ParentProfile(SoftDeleteModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="parent_profile",
    )
    father_name = models.CharField(max_length=150)
    mother_name = models.CharField(max_length=150, blank=True)
    guardian_name = models.CharField(max_length=150, blank=True)
    occupation = models.CharField(max_length=120, blank=True)
    annual_income = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    emergency_phone = models.CharField(max_length=20)
    address = models.TextField()
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"{self.father_name} ({self.user.email})"
