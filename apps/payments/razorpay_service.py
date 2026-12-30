"""Server-side Razorpay order creation, HMAC signature verification, and webhook validation."""
import hashlib
import hmac
from decimal import Decimal
import razorpay
from django.conf import settings


def get_razorpay_client():
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def create_razorpay_order(amount_inr: Decimal, receipt: str) -> dict:
    amount_paise = int(amount_inr * 100)
    if settings.RAZORPAY_KEY_ID.startswith("rzp_test_demo"):
        return {
            "id": f"order_demo_{receipt}",
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "status": "created",
        }
    client = get_razorpay_client()
    return client.order.create({"amount": amount_paise, "currency": "INR", "receipt": receipt, "payment_capture": 1})


def verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
    """Verify Razorpay checkout signature using HMAC-SHA256."""
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    secret = settings.RAZORPAY_KEY_SECRET.encode("utf-8")
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(body: bytes, signature: str) -> bool:
    """Verify Razorpay webhook X-Razorpay-Signature header."""
    if not signature:
        return False
    secret = settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8")
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
