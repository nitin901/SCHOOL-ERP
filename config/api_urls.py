from django.urls import include, path
from rest_framework import serializers, viewsets
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.accounts.permissions import HasRolePermission, IsAdminRole
from apps.accounts.models import UserRole
from apps.academics.models import SchoolClass, Subject
from apps.examinations.models import Exam
from apps.fees.models import StudentFee
from apps.students.models import Student


class StudentAPISerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.get_full_name", read_only=True)
    class_name = serializers.CharField(source="current_class.name", read_only=True)
    section_name = serializers.CharField(source="section.name", read_only=True)

    class Meta:
        model = Student
        fields = ["id", "admission_number", "roll_number", "name", "class_name", "section_name", "status"]


class SchoolClassSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolClass
        fields = ["id", "name", "numeric_order"]


class StudentFeeAPISerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.user.get_full_name", read_only=True)
    balance_due = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = StudentFee
        fields = ["id", "student_name", "installment_label", "due_date", "base_amount", "paid_amount", "balance_due", "status"]


class StudentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StudentAPISerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN, UserRole.PRINCIPAL, UserRole.VICE_PRINCIPAL, UserRole.TEACHER, UserRole.STUDENT, UserRole.PARENT)

    def get_queryset(self):
        user = self.request.user
        qs = Student.objects.select_related("user", "current_class", "section")
        if user.role == UserRole.STUDENT:
            return qs.filter(user=user)
        if user.role == UserRole.PARENT:
            return qs.filter(parent__user=user)
        return qs


class SchoolClassViewSet(viewsets.ModelViewSet):
    queryset = SchoolClass.objects.all()
    serializer_class = SchoolClassSerializer
    permission_classes = [IsAdminRole]


class StudentFeeViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StudentFeeAPISerializer
    permission_classes = [HasRolePermission]

    def get_queryset(self):
        user = self.request.user
        qs = StudentFee.objects.select_related("student__user")
        if user.role == UserRole.STUDENT:
            return qs.filter(student__user=user)
        if user.role == UserRole.PARENT:
            return qs.filter(student__parent__user=user)
        if user.is_admin_role or user.role == UserRole.ACCOUNTANT:
            return qs
        return qs.none()


router = DefaultRouter()
router.register("students", StudentViewSet, basename="api-students")
router.register("classes", SchoolClassViewSet, basename="api-classes")
router.register("fees", StudentFeeViewSet, basename="api-fees")

urlpatterns = [
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("accounts/", include("apps.accounts.api_urls")),
    path("", include(router.urls)),
]
