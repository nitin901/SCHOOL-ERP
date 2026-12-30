"""Role-based access control permissions for views and DRF APIs."""
from rest_framework.permissions import BasePermission
from .models import ADMIN_ROLES, UserRole

# Module-level menu & feature permission matrix
ROLE_MODULES = {
    UserRole.SUPER_ADMIN: {"*"},
    UserRole.SCHOOL_ADMIN: {"*"},
    UserRole.PRINCIPAL: {
        "dashboard", "students", "parents", "teachers", "employees", "admissions",
        "academics", "attendance", "timetable", "homework", "examinations", "fees",
        "library", "transport", "payroll", "inventory", "notifications", "reports", "website_cms",
    },
    UserRole.VICE_PRINCIPAL: {
        "dashboard", "students", "teachers", "admissions", "academics", "attendance",
        "timetable", "homework", "examinations", "notifications", "reports",
    },
    UserRole.TEACHER: {
        "dashboard", "students", "academics", "attendance", "timetable", "homework",
        "examinations", "library", "notifications",
    },
    UserRole.ACCOUNTANT: {
        "dashboard", "students", "fees", "payments", "payroll", "reports", "notifications",
    },
    UserRole.HR_MANAGER: {
        "dashboard", "teachers", "employees", "payroll", "attendance", "notifications", "reports",
    },
    UserRole.STUDENT: {
        "dashboard", "academics", "attendance", "timetable", "homework", "examinations",
        "fees", "library", "transport", "notifications",
    },
    UserRole.PARENT: {
        "dashboard", "students", "attendance", "timetable", "homework", "examinations",
        "fees", "payments", "transport", "notifications",
    },
    UserRole.LIBRARIAN: {"dashboard", "library", "students", "notifications"},
    UserRole.TRANSPORT_MANAGER: {"dashboard", "transport", "students", "notifications"},
    UserRole.EXAM_CONTROLLER: {
        "dashboard", "examinations", "academics", "students", "timetable", "reports", "notifications",
    },
}


def user_has_module_access(user, module_name: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    allowed = ROLE_MODULES.get(user.role, set())
    return "*" in allowed or module_name in allowed


class HasRolePermission(BasePermission):
    """DRF permission checking user.role against view.allowed_roles."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        allowed_roles = getattr(view, "allowed_roles", None)
        if not allowed_roles:
            return True
        return request.user.role in allowed_roles


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_superuser or request.user.role in ADMIN_ROLES)
        )
