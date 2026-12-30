from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.utils import generate_code


class PaymentTransaction(TimeStampedModel):
    class Method(models.TextChoices):
        RAZORPAY = "RAZORPAY", "Razorpay Online"
        CASH = "CASH", "Cash"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer / NEFT"
        CHEQUE = "CHEQUE", "Cheque"
        UPI = "UPI", "UPI"

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    receipt_number = models.CharField(max_length=40, unique=True, db_index=True, editable=False)
    student_fee = models.ForeignKey("fees.StudentFee", on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=Method.choices, default=Method.RAZORPAY)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CREATED, db_index=True)

    # Razorpay fields
    razorpay_order_id = models.CharField(max_length=100, blank=True, db_index=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, db_index=True)
    razorpay_signature = models.CharField(max_length=255, blank=True)

    paid_at = models.DateTimeField(null=True, blank=True)
    collected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = generate_code("RCP")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.receipt_number} - ₹{self.amount} ({self.status})"


class Refund(TimeStampedModel):
    payment = models.ForeignKey(PaymentTransaction, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.TextField()
    razorpay_refund_id = models.CharField(max_length=100, blank=True)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=20, choices=[("PROCESSED", "Processed"), ("PENDING", "Pending")], default="PROCESSED")
