from django.conf import settings

from .api_client import APIClient
from .middleware import _is_partner_approved


def portal_context(request):
    user = getattr(request, "portal_user", None) or request.session.get("user")
    unread_notifications = 0
    is_partner_pending = False

    if user and request.session.get("access_token"):
        role = user.get("role")
        if role in ("association", "merchant"):
            is_partner_pending = not _is_partner_approved(user)

        if request.path != "/notifications/unread-count/":
            client = APIClient(request)
            code, data = client.get("/api/notifications/unread-count/")
            if code == 200 and isinstance(data, dict):
                unread_notifications = int(data.get("unread", 0) or 0)
                request.session["unread_notifications"] = unread_notifications
            else:
                unread_notifications = int(request.session.get("unread_notifications", 0) or 0)
        else:
            unread_notifications = int(request.session.get("unread_notifications", 0) or 0)

    return {
        "current_user": user,
        "is_authenticated": bool(user),
        "user_role": user.get("role") if user else None,
        "is_partner_pending": is_partner_pending,
        "unread_notifications": unread_notifications,
        "backend_api_url": settings.BACKEND_API_URL,
    }
