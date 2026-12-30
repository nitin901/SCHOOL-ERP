from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "module", "object_id", "ip_address")
    list_filter = ("action", "module", "created_at")
    search_fields = ("description", "object_id", "user__email")
    readonly_fields = ("user", "action", "module", "object_id", "description", "ip_address", "user_agent", "metadata", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
