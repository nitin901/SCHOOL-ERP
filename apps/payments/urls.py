from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("pay/<int:fee_id>/", views.pay_fee, name="pay_fee"),
    path("verify/", views.verify_payment, name="verify_payment"),
    path("ledger/<int:ledger_id>/pay/", views.pay_ledger, name="pay_ledger"),
    path("ledger/verify/", views.verify_ledger_payment, name="verify_ledger_payment"),
    path("ledger/receipt/<int:receipt_id>/", views.fee_receipt_detail, name="fee_receipt_detail"),
    path("ledger/receipt/<int:receipt_id>/pdf/", views.fee_receipt_pdf, name="fee_receipt_pdf"),
    path("ledger/refund/<int:payment_id>/", views.refund_payment_view, name="refund_payment"),
    path("webhook/razorpay/", views.razorpay_webhook, name="razorpay_webhook"),
    path("receipt/<int:pk>/pdf/", views.receipt_pdf, name="receipt_pdf"),
]
