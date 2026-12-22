import uuid

from django.db import models

from records.models import Photo


class ExtractionProfile(models.Model):
    """How to find the fields on one kind of photo: a machine model, a log form or a device.
    A profile is never edited: a change makes a new version, so each result can name what it used."""

    name = models.CharField(max_length=60)
    version = models.PositiveIntegerField(default=1)
    category = models.CharField(max_length=15, choices=Photo.Category.choices)
    cycler_model = models.CharField(max_length=80, blank=True)  # empty: for any machine
    # Read by reader/extract.py, which describes the format.
    layout = models.JSONField()
    # Values read with less confidence than this are flagged. Not calibrated on real photos yet.
    min_confidence = models.FloatField(default=0.95)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "name", "-version"]
        constraints = [models.UniqueConstraint(fields=["name", "version"], name="one_profile_version")]


class ReadingJob(models.Model):
    """One try at reading one photo. This table holds the truth; the queue only carries the number."""

    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    photo = models.ForeignKey(Photo, on_delete=models.CASCADE, related_name="jobs")
    profile = models.ForeignKey(ExtractionProfile, null=True, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.QUEUED)
    attempt = models.PositiveSmallIntegerField(default=1)
    token_hash = models.CharField(max_length=64)
    error = models.CharField(max_length=200, blank=True)
    queued_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-queued_at"]
        indexes = [models.Index(fields=["status", "queued_at"])]


class ReadingResult(models.Model):
    """What the photo reader returned, kept as it came. A later reading adds a new result."""

    photo = models.ForeignKey(Photo, on_delete=models.CASCADE, related_name="results")
    engine = models.CharField(max_length=60)
    engine_version = models.CharField(max_length=60)
    profile = models.ForeignKey(ExtractionProfile, on_delete=models.PROTECT, related_name="+")
    quality = models.JSONField(default=dict)
    lines = models.JSONField(default=list)
    fields = models.JSONField(default=list)
    seconds = models.FloatField()
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    @property
    def profile_min_confidence(self):
        return self.profile.min_confidence
