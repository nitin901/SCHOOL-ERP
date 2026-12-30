from decimal import Decimal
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
        DEBIT_CARD = "DEBIT_CARD", "Debit Card"
        CREDIT_CARD = "CREDIT_CARD", "Credit Card"
        NET_BANKING = "NET_BANKING", "Net Banking"

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    receipt_number = models.CharField(max_length=40, unique=True, db_index=True, editable=False)
    student_fee = models.ForeignKey("fees.StudentFee", on_delete=models.PROTECT, related_name="payments", null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=Method.choices, default=Method.RAZORPAY)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CREATED, db_index=True)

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


class FeePayment(TimeStampedModel):
    """Enterprise immutable fee payment record linked to StudentFeeLedger and StudentFeeCharge."""

    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        UPI = "UPI", "UPI"
        DEBIT_CARD = "DEBIT_CARD", "Debit Card"
        CREDIT_CARD = "CREDIT_CARD", "Credit Card"
        NET_BANKING = "NET_BANKING", "Net Banking"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer / NEFT"
        CHEQUE = "CHEQUE", "Cheque"
        RAZORPAY = "RAZORPAY", "Online Payment Gateway (Razorpay)"

    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    payment_reference = models.CharField(max_length=48, unique=True, db_index=True, editable=False)
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="fee_payments")
    ledger = models.ForeignKey("fees.StudentFeeLedger", on_delete=models.PROTECT, related_name="payments")
    charge = models.ForeignKey("fees.StudentFeeCharge", on_delete=models.PROTECT, null=True, blank=True, related_name="payments")

    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=24, choices=Method.choices, default=Method.RAZORPAY, db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INITIATED, db_index=True)

    gateway_order_id = models.CharField(max_length=100, blank=True, db_index=True)
    gateway_payment_id = models.CharField(max_length=100, blank=True, db_index=True)
    gateway_signature = models.CharField(max_length=255, blank=True)
    idempotency_key = models.CharField(max_length=100, unique=True, null=True, blank=True)

    collected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True, db_index=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["student", "status", "paid_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.payment_reference:
            self.payment_reference = generate_code("PAY")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.payment_reference} | ₹{self.amount} ({self.status})"


class FeeReceipt(TimeStampedModel):
    """Official fee receipt generated only after confirmed payment."""

    receipt_number = models.CharField(max_length=48, unique=True, db_index=True, editable=False)
    payment = models.OneToOneField(FeePayment, on_delete=models.PROTECT, related_name="receipt")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="fee_receipts")
    session = models.ForeignKey("academics.AcademicSession", on_delete=models.PROTECT, related_name="fee_receipts")

    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    late_fee_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2)
    previous_balance = models.DecimalField(max_digits=12, decimal_places=2)
    remaining_balance = models.DecimalField(max_digits=12, decimal_places=2)

    fee_heads_snapshot = models.JSONField(default=list)
    issued_at = models.DateTimeField(auto_now_add=True)
    emailed_to = models.EmailField(blank=True)
    emailed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-issued_at"]

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = generate_code("RCPT")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.receipt_number} - ₹{self.amount_paid}"


class FeeRefund(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSED = "PROCESSED", "Processed"
        REJECTED = "REJECTED", "Rejected"

    refund_reference = models.CharField(max_length=48, unique=True, editable=False)
    payment = models.ForeignKey(FeePayment, on_delete=models.PROTECT, related_name="refunds")
    ledger = models.ForeignKey("fees.StudentFeeLedger", on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField()
    gateway_refund_id = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PROCESSED)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    processed_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.refund_reference:
            self.refund_reference = generate_code("RFD")
        super().save(*args, **kwargs)


class PaymentWebhookEvent(TimeStampedModel):
    """Idempotent log of payment gateway webhooks."""

    event_id = models.CharField(max_length=120, unique=True, db_index=True)
    event_type = models.CharField(max_length=80)
    gateway_order_id = models.CharField(max_length=100, blank=True, db_index=True)
    gateway_payment_id = models.CharField(max_length=100, blank=True, db_index=True)
    signature_verified = models.BooleanField(default=False)
    payload = models.JSONField(default=dict)
    processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)
