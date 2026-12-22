import hmac
import os

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import Http404, HttpResponse, JsonResponse
from prometheus_client import CollectorRegistry, generate_latest, multiprocess
from prometheus_client.core import REGISTRY, GaugeMetricFamily


def live(request):
    return JsonResponse({"status": "ok"})


def ready(request):
    """Whether this process can serve people: database, cache and photo storage."""
    checks = {}
    for name, check in (("database", _database), ("cache", _cache), ("storage", _storage)):
        try:
            check()
            checks[name] = "ok"
        except Exception as error:  # any failure at all means "not ready"
            checks[name] = type(error).__name__
    healthy = all(result == "ok" for result in checks.values())
    return JsonResponse({"status": "ok" if healthy else "failing", **checks}, status=200 if healthy else 503)


def _database():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")


def _cache():
    cache.set("health", 1, 5)
    if cache.get("health") != 1:
        raise RuntimeError


def _storage():
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    if not os.access(settings.MEDIA_ROOT, os.W_OK):
        raise PermissionError


class PlatformCollector:
    """Figures that live in the database, worked out when Prometheus asks."""

    def collect(self):
        from reports import data

        counts = data.overview()
        for name in ("doctors_waiting", "access_requests_waiting", "waiting_for_patient", "waiting_for_review",
                     "questions_open", "photo_bytes", "photo_count", "deliveries_failed", "refused_this_week"):
            yield GaugeMetricFamily(f"pd_{name}", name.replace("_", " "), value=counts[name])
        yield GaugeMetricFamily("pd_failed_sign_ins", "failed sign-ins in 7 days", value=counts["failed_sign_ins_this_week"])
        reading = data.reading_stats(days=1)
        yield GaugeMetricFamily("pd_photo_jobs_waiting", "photos waiting to be read", value=reading["waiting"])
        yield GaugeMetricFamily("pd_photo_jobs_failed", "photos not read in 24 hours", value=reading["failed"])
        yield GaugeMetricFamily("pd_photo_oldest_wait_seconds", "age of the oldest waiting photo",
                                value=data.oldest_waiting_photo())
        yield GaugeMetricFamily("pd_photo_read_seconds", "median time to read a photo", value=reading["median_seconds"] or 0)
        backup = data.last_backup()
        yield GaugeMetricFamily("pd_backup_last_timestamp_seconds", "time of the last good backup",
                                value=backup.at.timestamp() if backup and backup.kind == "backup_done" else 0)


def metrics(request):
    given = request.headers.get("Authorization", "")
    if not settings.DEBUG and not (
        settings.METRICS_TOKEN and hmac.compare_digest(given.encode(), f"Bearer {settings.METRICS_TOKEN}".encode())
    ):
        raise Http404
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
    else:
        registry = REGISTRY
    platform = CollectorRegistry()
    platform.register(PlatformCollector())
    return HttpResponse(generate_latest(registry) + generate_latest(platform), content_type="text/plain; version=0.0.4")
