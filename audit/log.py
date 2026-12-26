import ipaddress
import logging

from django.conf import settings

from .models import AuditLog, SystemEvent

logger = logging.getLogger("audit")


def client_ip(request):
    """The caller's address, believing only as many proxies as we run."""
    address = request.META.get("REMOTE_ADDR", "")
    if settings.TRUSTED_PROXIES:
        hops = [hop.strip() for hop in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if hop.strip()]
        if hops:
            address = hops[-min(settings.TRUSTED_PROXIES, len(hops))]
    try:
        return str(ipaddress.ip_address(address))
    except ValueError:
        return None


def record(action, request=None, *, actor=None, resource=None, patient=None, outcome="ok", **detail):
    """Add one audit entry. Never put a name, a contact or a reading in `detail`."""
    if actor is None and request is not None and getattr(request.user, "is_authenticated", False):
        actor = request.user
    AuditLog.objects.create(
        action=action,
        outcome=outcome,
        actor=actor,
        actor_role=actor.role if actor else "",
        resource_type=resource._meta.model_name if resource is not None else "",
        resource_id=str(resource.pk) if resource is not None else "",
        patient=patient,
        ip=client_ip(request) if request is not None else None,
        detail=detail,
    )


def system_event(kind, message, severity="info", **detail):
    logger.log(logging.ERROR if severity == "error" else logging.INFO, "%s: %s", kind, message)
    return SystemEvent.objects.create(kind=kind, message=message[:300], severity=severity, detail=detail)
