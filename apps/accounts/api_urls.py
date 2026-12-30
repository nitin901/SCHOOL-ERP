from rest_framework.routers import DefaultRouter
from .api import LoginHistoryViewSet, UserViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="api-users")
router.register("login-history", LoginHistoryViewSet, basename="api-login-history")

urlpatterns = router.urls
