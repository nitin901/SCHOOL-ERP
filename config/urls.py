"""Root URL configuration for School ERP & Public Website."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def health_check(request):
    return JsonResponse({"status": "ok", "service": "school_erp"})


urlpatterns = [
    path("health/", health_check, name="health_check"),
    path("django-admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    # ERP Modules
    path("erp/", include("apps.reports.urls")),
    path("erp/students/", include("apps.students.urls")),
    path("erp/teachers/", include("apps.teachers.urls")),
    path("erp/admissions/", include("apps.admissions.urls")),
    path("erp/academics/", include("apps.academics.urls")),
    path("erp/attendance/", include("apps.attendance.urls")),
    path("erp/timetable/", include("apps.timetable.urls")),
    path("erp/homework/", include("apps.homework.urls")),
    path("erp/examinations/", include("apps.examinations.urls")),
    path("erp/fees/", include("apps.fees.urls")),
    path("erp/payments/", include("apps.payments.urls")),
    path("erp/library/", include("apps.library.urls")),
    path("erp/transport/", include("apps.transport.urls")),
    path("erp/payroll/", include("apps.payroll.urls")),
    path("erp/inventory/", include("apps.inventory.urls")),
    path("erp/notifications/", include("apps.notifications.urls")),
    # REST API & OpenAPI Docs
    path("api/v1/", include("config.api_urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # Public School Website & CMS (root)
    path("", include("apps.website_cms.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
