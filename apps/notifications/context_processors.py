from .models import Notification


def notifications_context(request):
    if hasattr(request, "user") and request.user.is_authenticated:
        try:
            unread_qs = Notification.objects.filter(recipient=request.user, is_read=False)
            return {
                "unread_notifications_count": unread_qs.count(),
                "recent_notifications": unread_qs[:5],
            }
        except Exception:
            pass
    return {"unread_notifications_count": 0, "recent_notifications": []}
