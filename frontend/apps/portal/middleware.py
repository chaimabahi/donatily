from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

from apps.portal.api_client import APIClient


def _is_partner_approved(user):
    role = user.get("role")
    if role == "admin":
        return True
    if not user.get("is_verified") or not user.get("is_active", True):
        return False
    profile = user.get("profile")
    if isinstance(profile, dict) and profile.get("status") != "approved":
        return False
    return True


def _is_partner_blocked(user):
    if not user.get("is_active", True):
        return True
    profile = user.get("profile")
    if isinstance(profile, dict) and profile.get("status") in ("rejected", "suspended"):
        return True
    return False


class PortalAuthMiddleware:
    """Protects routes by role, syncs live approval status, and blocks actions until admin approves."""

    def __init__(self, get_response):
        self.get_response = get_response

    def _sync_partner_session(self, request, user):
        """Refresh pending user's status from backend so admin approval takes effect immediately."""
        if not user or user.get("role") not in ("association", "merchant"):
            return user
        if not request.session.get("access_token"):
            return user
        if _is_partner_approved(user):
            return user
        code, fresh = APIClient(request).get("/api/auth/me/")
        if code == 200 and isinstance(fresh, dict):
            request.session["user"] = fresh
            request.session.modified = True
            request.portal_user = fresh
            return fresh
        if code == 401:
            return None
        return user

    def _enforce_pending_readonly(self, request, user, fallback_url):
        if _is_partner_approved(user):
            return None
        is_write_post = request.method == "POST"
        is_action_get = any(seg in request.path for seg in ("/new/", "/edit/", "/delete/"))
        if is_write_post or is_action_get:
            messages.error(
                request,
                "Action bloquée : votre compte doit d'abord être approuvé par l'administrateur.",
            )
            return redirect(fallback_url)
        return None

    def __call__(self, request):
        user = request.session.get("user")
        request.portal_user = user
        path = request.path

        if path.startswith("/association/"):
            if not user:
                messages.warning(request, "Veuillez vous connecter pour accéder à l'espace association.")
                return redirect(f"{reverse('portal-login')}?next={path}")
            if user.get("role") != "association":
                messages.error(request, "Accès réservé aux associations.")
                return redirect("portal-dashboard-router")
            user = self._sync_partner_session(request, user)
            if user is None or _is_partner_blocked(user):
                request.session.flush()
                messages.error(request, "Votre compte association a été refusé ou suspendu par l'administrateur.")
                return redirect("portal-login")
            blocked_resp = self._enforce_pending_readonly(request, user, "association-dashboard")
            if blocked_resp is not None:
                return blocked_resp

        elif path.startswith("/merchant/"):
            if not user:
                messages.warning(request, "Veuillez vous connecter pour accéder à l'espace commerçant.")
                return redirect(f"{reverse('portal-login')}?next={path}")
            if user.get("role") != "merchant":
                messages.error(request, "Accès réservé aux commerçants partenaires.")
                return redirect("portal-dashboard-router")
            user = self._sync_partner_session(request, user)
            if user is None or _is_partner_blocked(user):
                request.session.flush()
                messages.error(request, "Votre compte commerçant a été refusé ou suspendu par l'administrateur.")
                return redirect("portal-login")
            blocked_resp = self._enforce_pending_readonly(request, user, "merchant-dashboard")
            if blocked_resp is not None:
                return blocked_resp

        elif path == "/profile/" and user and user.get("role") in ("association", "merchant"):
            user = self._sync_partner_session(request, user)
            if user is not None and not _is_partner_approved(user) and request.method == "POST":
                messages.error(request, "Action bloquée : votre compte doit d'abord être approuvé par l'administrateur.")
                return redirect("portal-profile")

        elif path.startswith("/admin-portal/"):
            if not user:
                messages.warning(request, "Veuillez vous connecter pour accéder à l'espace administrateur.")
                return redirect(f"{reverse('portal-login')}?next={path}")
            if user.get("role") != "admin":
                messages.error(request, "Accès réservé aux administrateurs.")
                return redirect("portal-dashboard-router")

        return self.get_response(request)
