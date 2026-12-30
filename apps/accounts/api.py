from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import LoginHistory, User
from .permissions import IsAdminRole


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "first_name", "last_name", "full_name",
            "role", "role_display", "phone", "is_active", "is_email_verified",
            "is_2fa_enabled", "date_joined",
        ]
        read_only_fields = ["id", "date_joined"]


class LoginHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginHistory
        fields = ["id", "email_attempted", "ip_address", "success", "failure_reason", "timestamp"]


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdminRole]
    search_fields = ["email", "first_name", "last_name", "username"]
    filterset_fields = ["role", "is_active"]

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def me(self, request):
        return Response(self.get_serializer(request.user).data)


class LoginHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = LoginHistory.objects.select_related("user")
    serializer_class = LoginHistorySerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["success"]
