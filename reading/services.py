"""Hands photos to the reader and takes the results back."""

import secrets
from datetime import timedelta

from celery import current_app
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import ApiSession
from audit.log import system_event
from records.services import apply_result, reading_finished

from .models import ExtractionProfile, ReadingJob, ReadingResult

J = ReadingJob.Status
UNFINISHED = (J.QUEUED, J.RUNNING)


def profile_for(photo):
    """The newest active profile for this kind of photo, preferring the patient's own machine."""
    profiles = ExtractionProfile.objects.filter(category=photo.category, active=True)
    model = photo.submission.patient.cycler_model
    own = profiles.filter(cycler_model__iexact=model).first() if model else None
    return own or profiles.filter(cycler_model="").first()


def queue(photo, attempt=1):
    token = secrets.token_urlsafe(24)
    job = ReadingJob.objects.create(
        photo=photo, profile=profile_for(photo), attempt=attempt, token_hash=ApiSession.hash(token)
    )
    if job.profile is None:
        finish(job, J.FAILED, "no profile for this kind of photo")
        reading_finished(photo.submission)
    elif settings.CELERY_TASK_ALWAYS_EAGER:
        transaction.on_commit(lambda: read_here(job.pk))
    else:
        transaction.on_commit(
            lambda: current_app.send_task("reader.read_photo", args=[str(job.pk), token], queue="photos")
        )
    return job


def read_here(job_id):
    """Without a queue (local work and small tests), read in this process."""
    job = ReadingJob.objects.select_related("photo", "profile").get(pk=job_id)
    try:
        from reader.engine import read_picture

        with job.photo.file.open() as file:
            result = read_picture(file.read(), job.profile.layout)
    except ImportError:
        return fail(job, "the photo reader is not installed (requirements-reader.txt)", again=False)
    except Exception as error:
        return fail(job, type(error).__name__, again=False)
    take_result(job, result)


def finish(job, status, error=""):
    job.status, job.error, job.finished_at = status, error[:200], timezone.now()
    job.save(update_fields=["status", "error", "finished_at"])


def _still_open(job):
    """Lock the job, or return None when another try already settled it."""
    return ReadingJob.objects.select_for_update().filter(pk=job.pk, status__in=UNFINISHED).first()


@transaction.atomic
def take_result(job, data):
    job = _still_open(job)
    if job is None:
        return
    result = ReadingResult.objects.create(
        photo=job.photo, profile=job.profile, **{k: data[k] for k in (
            "engine", "engine_version", "quality", "lines", "fields", "seconds")}
    )
    finish(job, J.DONE)
    apply_result(result)
    reading_finished(job.photo.submission)


@transaction.atomic
def fail(job, error, again):
    """Try again a few times, then hand the photo back with empty fields to fill in."""
    job = _still_open(job)
    if job is None:
        return
    finish(job, J.FAILED, error)
    if again and job.attempt < settings.READING_ATTEMPTS:
        queue(job.photo, job.attempt + 1)
        return
    system_event("photo_not_read", f"A photo could not be read: {error}", "warning", photo=str(job.photo_id))
    reading_finished(job.photo.submission)


def requeue_stalled():
    """Jobs that never came back, for example because the queue or a worker was restarted."""
    now = timezone.now()
    stalled = ReadingJob.objects.filter(
        Q(status=J.RUNNING, started_at__lt=now - settings.READING_TIMEOUT)
        | Q(status=J.QUEUED, queued_at__lt=now - max(settings.READING_TIMEOUT * 3, timedelta(minutes=15)))
    )
    for job in stalled[:200]:
        fail(job, "timed out", again=True)
