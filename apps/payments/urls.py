from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("pay/<int:fee_id>/", views.pay_fee, name="pay_fee"),
    path("verify/", views.verify_payment, name="verify_payment"),
    path("webhook/razorpay/", views.razorpay_webhook, name="razorpay_webhook"),
    path("receipt/<int:pk>/pdf/", views.receipt_pdf, name="receipt_pdf"),
]
