import json
import logging

import boto3
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from .models import ActivityLog, Notification, User

logger = logging.getLogger(__name__)


def _dispatch_external_notification(user, title, body, link="", *, admin_alert=False, email_admin=False):
    """Publish admin alerts to Amazon SNS and user notifications via email."""
    topic_arn = getattr(settings, "AWS_SNS_TOPIC_ARN", "")
    if admin_alert and topic_arn:
        try:
            sns = boto3.client("sns", region_name=getattr(settings, "AWS_SNS_REGION", "us-east-1"))
            message_text = (
                f"Donatily — Alerte Administrateur\n\n"
                f"Titre : {title}\n"
                f"Message : {body}\n"
                + (f"Lien : {link}\n" if link else "")
            )
            sns.publish(
                TopicArn=topic_arn,
                Subject=f"[Donatily] {title}"[:100],
                Message=message_text,
                MessageAttributes={
                    "recipient_role": {"DataType": "String", "StringValue": str(user.role)},
                },
            )
        except Exception as exc:
            logger.warning("SNS publish failed for %s: %s", user.email, exc)

    email_notifications_enabled = getattr(settings, "EMAIL_NOTIFICATIONS_ENABLED", False)
    if email_notifications_enabled and email_admin and user.role == User.Role.ADMIN and user.email:
        try:
            send_mail(
                subject=f"[Donatily] {title}",
                message=f"{body}\n\n{link}".strip(),
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@donatily.tn"),
                recipient_list=[user.email],
                fail_silently=False,
            )
            logger.info("Email notification sent to %s: %s", user.email, title)
        except Exception as exc:
            logger.warning("SMTP email failed for %s: %s", user.email, exc)


def notify(user, title, body, link="", *, admin_alert=False, email_admin=False):
    notification = Notification.objects.create(recipient=user, title=title, body=body, link=link)
    _dispatch_external_notification(
        user,
        title,
        body,
        link,
        admin_alert=admin_alert,
        email_admin=email_admin,
    )
    return notification


def mark_read(notification):
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])
    return notification


def log_activity(actor, action, entity_type, entity_id, message, metadata=None):
    return ActivityLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity_type,
        entity_id="" if entity_id is None else str(entity_id),
        message=message,
        metadata=metadata or {},
    )


def _home_link(user):
    if user.role == User.Role.ASSOCIATION:
        return "/association/"
    if user.role == User.Role.MERCHANT:
        return "/merchant/"
    return "/admin-panel/"


@transaction.atomic
def review_account(*, user_id, actor, action, reason=""):
    user = User.objects.select_for_update().get(pk=user_id)
    if user.role == User.Role.ADMIN:
        raise ValidationError({"detail": "Le compte administrateur ne se modère pas ici."})
    profile = user.association_profile if user.role == User.Role.ASSOCIATION else user.merchant_profile
    reason = (reason or "").strip()
    if action == "approve":
        user.is_active = True
        user.is_verified = True
        profile.status = "approved"
        profile.rejection_reason = ""
        title, body = "Compte approuvé", "Votre compte Donatily est vérifié."
    elif action == "reject":
        reason = reason or "Compte refusé par l'administrateur."
        user.is_active = False
        user.is_verified = False
        profile.status = "rejected"
        profile.rejection_reason = reason
        title, body = "Compte refusé", reason
    elif action == "suspend":
        user.is_active = False
        user.is_verified = False
        profile.status = "suspended"
        profile.rejection_reason = reason
        title, body = "Compte suspendu", reason or "Votre compte a été suspendu."
    elif action == "reactivate":
        user.is_active = True
        user.is_verified = True
        profile.status = "approved"
        profile.rejection_reason = ""
        title, body = "Compte réactivé", "Votre compte est de nouveau actif."
    else:
        raise ValidationError({"action": "Action inconnue."})
    user.save(update_fields=["is_active", "is_verified"])
    profile.save(update_fields=["status", "rejection_reason", "updated_at"])
    notify(user, title, body, _home_link(user))
    log_activity(actor, f"account.{action}", "user", user.pk, f"{user.email} : {action}.")
    return user


def validate_uploaded_image(uploaded):
    if uploaded.size > 5 * 1024 * 1024:
        raise ValidationError("L'image dépasse 5 Mo.")
    content_type = getattr(uploaded, "content_type", "") or ""
    if content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValidationError("Formats acceptés : JPEG, PNG ou WEBP.")
    try:
        uploaded.seek(0)
        image = Image.open(uploaded)
        image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError("Le fichier n'est pas une image valide.") from exc
    finally:
        uploaded.seek(0)


def absolute_media(request, file_field):
    if not file_field:
        return None
    try:
        url = file_field.url
    except ValueError:
        return None
    if request is not None and str(url).startswith("/"):
        return request.build_absolute_uri(url)
    return url
