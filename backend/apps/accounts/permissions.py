from rest_framework.permissions import SAFE_METHODS, BasePermission


def is_partner_approved(user):
    if not user or not user.is_authenticated:
        return False
    if user.role == "admin":
        return True
    if not user.is_active or not user.is_verified:
        return False
    if user.role == "association":
        profile = getattr(user, "association_profile", None)
        return profile is not None and profile.status == "approved"
    if user.role == "merchant":
        profile = getattr(user, "merchant_profile", None)
        return profile is not None and profile.status == "approved"
    return False


def is_partner_not_rejected(user):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.role == "admin":
        return True
    if user.role == "association":
        profile = getattr(user, "association_profile", None)
        return profile is not None and profile.status not in ("rejected", "suspended")
    if user.role == "merchant":
        profile = getattr(user, "merchant_profile", None)
        return profile is not None and profile.status not in ("rejected", "suspended")
    return False


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "admin")


class IsAssociation(BasePermission):
    message = "Votre compte association doit être approuvé par l'administrateur pour effectuer cette action."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated and request.user.role == "association"):
            return False
        if request.method in SAFE_METHODS:
            return is_partner_not_rejected(request.user)
        return is_partner_approved(request.user)


class IsMerchant(BasePermission):
    message = "Votre compte commerçant doit être approuvé par l'administrateur pour effectuer cette action."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated and request.user.role == "merchant"):
            return False
        if request.method in SAFE_METHODS:
            return is_partner_not_rejected(request.user)
        return is_partner_approved(request.user)


class IsApprovedPartner(BasePermission):
    message = "Votre compte doit être approuvé par l'administrateur pour effectuer cette action."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return is_partner_not_rejected(request.user)
        return is_partner_approved(request.user)


class IsVerifiedUser(BasePermission):
    message = "Le compte doit être vérifié par un administrateur."

    def has_permission(self, request, view):
        return is_partner_approved(request.user)
