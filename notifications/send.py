"""Tell someone that something is waiting for them."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.module_loading import import_string

from accounts.contacts import is_phone
from audit.log import system_event

from .models import Delivery, DeviceToken, Notification
from .providers import Email, GoneAway
from .texts import text_for

C, S = Delivery.Channel, Delivery.Status


def notify(user, kind, resource=None):
    """Add a message in the app, and a push message if the person agreed to those."""
    if not user.is_active:
        return None
    notification = Notification.objects.create(
        user=user, kind=kind,
        resource_type=resource._meta.model_name if resource is not None else "",
        resource_id=str(resource.pk) if resource is not None else "",
    )
    if user.outside_messages:
        for device in user.device_tokens.all():
            _queue(C.PUSH, device.token, kind, user.language, notification)
    return notification


def send_account_message(address, kind, language, code=""):
    """By SMS or email: codes, account warnings and the plain "open the app" reminder."""
    _queue(C.SMS if is_phone(address) else C.EMAIL, address, kind, language, secret=code)


def _queue(channel, address, kind, language, notification=None, secret=""):
    from .tasks import deliver

    delivery = Delivery.objects.create(
        channel=channel, address=address, kind=kind, language=language, notification=notification, secret=secret,
        # If the queue loses the job, retry_waiting picks it up after this time.
        next_try_at=timezone.now() + timedelta(minutes=2),
    )
    transaction.on_commit(lambda: deliver.delay(delivery.pk))


def attempt(delivery_id):
    """Try once. A failure is written down and tried again later, further apart each time."""
    now = timezone.now()
    with transaction.atomic():
        delivery = Delivery.objects.select_for_update().filter(pk=delivery_id, status=S.WAITING).first()
        if delivery is None:
            return
        delivery.attempts += 1
        delivery.next_try_at = now + timedelta(minutes=2 ** (delivery.attempts + 1))
        delivery.save(update_fields=["attempts", "next_try_at"])
    if delivery.secret and now - delivery.created_at > settings.CONTACT_CODE_LIFE:
        return _finish(delivery, S.FAILED, "The code expired before it could be sent.")
    values = {"code": delivery.secret} if delivery.secret else {}
    text = text_for(delivery.kind, delivery.language, **values)
    try:
        if delivery.channel == C.PUSH:
            note = delivery.notification
            data = {"kind": note.kind, "notification": str(note.pk)}
            import_string(settings.PUSH_PROVIDER)().send(delivery.address, text, data)
        elif delivery.channel == C.SMS:
            import_string(settings.SMS_PROVIDER)().send(delivery.address, text)
        else:
            Email().send(delivery.address, text)
    except GoneAway:
        DeviceToken.objects.filter(token=delivery.address).delete()
        _finish(delivery, S.FAILED, "The phone no longer receives messages.")
    except Exception as error:  # whatever the provider raises, the delivery must be retried
        if delivery.attempts >= Delivery.MAX_ATTEMPTS:
            _finish(delivery, S.FAILED, type(error).__name__)
            system_event("delivery_failed", f"A {delivery.channel} message could not be sent.", "warning",
                         delivery=delivery.pk)
        else:
            Delivery.objects.filter(pk=delivery.pk).update(error=type(error).__name__)
    else:
        _finish(delivery, S.SENT)


def _finish(delivery, status, error=""):
    delivery.status, delivery.error, delivery.secret = status, error, ""
    delivery.sent_at = timezone.now() if status == S.SENT else None
    delivery.save(update_fields=["status", "error", "secret", "sent_at"])


def retry_waiting():
    due = Delivery.objects.filter(status=S.WAITING, next_try_at__lte=timezone.now())
    for pk in due.values_list("pk", flat=True)[:200]:
        attempt(pk)


def remind_unread_questions():
    """One plain SMS or email when a doctor's question stays unread for a day."""
    old = timezone.now() - settings.UNREAD_QUESTION_REMINDER
    waiting = Notification.objects.filter(kind="question_asked", read_at=None, at__lte=old).filter(
        ~Q(deliveries__kind="question_reminder"), user__status="active", user__outside_messages=True
    )
    for note in waiting.select_related("user").distinct():
        contact = note.user.contact
        _queue(C.SMS if is_phone(contact) else C.EMAIL, contact, "question_reminder", note.user.language, note)
