from django.urls import path
from . import views

app_name = "payroll"

urlpatterns = [
    path("", views.payroll_list, name="payroll_list"),
    path("generate/", views.generate_monthly_payroll, name="generate_payroll"),
    path("payslip/<int:pk>/pdf/", views.payslip_pdf, name="payslip_pdf"),
]
