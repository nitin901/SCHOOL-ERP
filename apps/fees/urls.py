from django.urls import path
from . import views

app_name = "fees"

urlpatterns = [
    path("", views.fee_list, name="fee_list"),
    # Fee Heads
    path("heads/", views.fee_head_list, name="fee_head_list"),
    path("heads/<int:pk>/toggle/", views.fee_head_toggle, name="fee_head_toggle"),
    path("heads/<int:pk>/delete/", views.fee_head_delete, name="fee_head_delete"),
    # Fee Structures
    path("structures/", views.fee_structure_list, name="fee_structure_list"),
    path("structures/<int:pk>/", views.fee_structure_detail, name="fee_structure_detail"),
    path("structures/<int:pk>/installments/", views.fee_structure_generate_installments, name="fee_structure_installments"),
    path("structures/<int:pk>/publish/", views.fee_structure_publish, name="fee_structure_publish"),
    path("structures/<int:pk>/copy/", views.fee_structure_copy, name="fee_structure_copy"),
    path("structures/<int:pk>/allocate/", views.fee_structure_allocate_class, name="fee_structure_allocate"),
    # Student Ledger & Late Fee Waiver
    path("ledger/<int:pk>/", views.student_ledger_detail, name="student_ledger_detail"),
    path("charge/<int:charge_id>/waive-late-fee/", views.waive_charge_late_fee, name="waive_late_fee"),
    # Discounts & Scholarships
    path("discounts/", views.discount_list, name="discount_list"),
    path("discounts/<int:pk>/approve/", views.approve_discount_view, name="approve_discount"),
    path("scholarships/<int:pk>/approve/", views.approve_scholarship_view, name="approve_scholarship"),
    # Defaulters & Reports
    path("defaulters/", views.defaulter_dashboard, name="defaulter_dashboard"),
    path("defaulters/<int:ledger_id>/remind/", views.send_defaulter_reminder, name="send_defaulter_reminder"),
    path("reports/", views.fee_reports_hub, name="fee_reports_hub"),
]
