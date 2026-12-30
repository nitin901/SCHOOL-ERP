from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("dashboard/admin/", views.admin_dashboard, name="admin_dashboard"),
    path("dashboard/principal/", views.principal_dashboard, name="principal_dashboard"),
    path("dashboard/teacher/", views.teacher_dashboard, name="teacher_dashboard"),
    path("dashboard/accountant/", views.accountant_dashboard, name="accountant_dashboard"),
    path("dashboard/hr/", views.hr_dashboard, name="hr_dashboard"),
    path("dashboard/parent/", views.parent_dashboard, name="parent_dashboard"),
    path("dashboard/student/", views.student_dashboard, name="student_dashboard"),
    path("search/", views.global_search, name="global_search"),
    path("exports/financial.xlsx", views.export_financial_excel, name="export_financial_excel"),
    # CMS Admin
    path("cms/", views.cms_dashboard, name="cms_dashboard"),
    path("cms/pages/new/", views.cms_page_edit, name="cms_page_create"),
    path("cms/pages/<int:pk>/edit/", views.cms_page_edit, name="cms_page_edit"),
    path("cms/news/new/", views.cms_news_create, name="cms_news_create"),
    path("cms/events/new/", views.cms_event_create, name="cms_event_create"),
]
