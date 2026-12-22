import shutil
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from audit.log import system_event
from audit.models import AuditLog, SystemEvent

from . import data


def warn_once(kind, message, hours=6, **detail):
    """At most one event of a kind in a few hours, so a lasting problem does not flood the list."""
    if not SystemEvent.objects.filter(kind=kind, at__gte=timezone.now() - timedelta(hours=hours)).exists():
        system_event(kind, message, "error", **detail)


@shared_task(name="reports.check_health")
def check_health():
    if data.oldest_waiting_photo() > 1800:
        warn_once("photo_queue_slow", "Photos have been waiting to be read for more than 30 minutes.")
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    disk = shutil.disk_usage(settings.MEDIA_ROOT)
    if disk.used / disk.total > 0.85:
        warn_once("storage_low", "The photo volume is more than 85% full.")
    refused = AuditLog.objects.filter(outcome="denied", at__gte=timezone.now() - timedelta(minutes=10))
    for actor in set(refused.values_list("actor", flat=True)):
        if actor and refused.filter(actor=actor).count() >= 20:
            warn_once("many_refusals", "One account was refused access many times in 10 minutes.", account=actor)
    backup = data.last_backup()
    if not settings.DEBUG and (backup is None or timezone.now() - backup.at > timedelta(hours=26)):
        warn_once("backup_missing", "No backup has reported in for more than 26 hours.")
