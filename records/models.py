import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from accounts.models import private_path


class FieldDefinition(models.Model):
    """One field the platform records. Held as data, so that clinicians can change labels, units,
    ranges and what is required without a new release. The first set follows the data dictionary."""

    class Kind(models.TextChoices):
        APD = "apd", "APD treatment"
        CAPD = "capd", "CAPD day"
        MEASUREMENT = "measurement", "Blood pressure, weight or temperature"

    class Part(models.TextChoices):
        MAIN = "main"  # once per submission
        CYCLE = "cycle"  # APD: once per cycle
        EXCHANGE = "exchange"  # CAPD: once per exchange, its bag included
        BAG = "bag"  # APD: once per solution bag

    class Type(models.TextChoices):
        DATE = "date"
        TIME = "time"
        INTEGER = "integer"
        DECIMAL = "decimal"
        SIGNED = "signed"  # a whole number that may be negative
        DURATION = "duration"  # stored in minutes
        CHOICE = "choice"
        TEXT = "text"

    kind = models.CharField(max_length=12, choices=Kind.choices)
    part = models.CharField(max_length=10, choices=Part.choices, default=Part.MAIN)
    key = models.CharField(max_length=40, unique=True)
    label_en = models.CharField(max_length=80)
    label_ar = models.CharField(max_length=80)
    type = models.CharField(max_length=10, choices=Type.choices)
    unit = models.CharField(max_length=10, blank=True)
    choices = models.JSONField(default=list, blank=True)  # [[value, English, Arabic], ...]
    required = models.BooleanField(default=False)
    # Outside this range the patient is asked to look again. Empty until a clinician sets it.
    low = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    high = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "order", "id"]

    def __str__(self):
        return self.key


class Submission(models.Model):
    """What a patient or caregiver sends at one time. A confirmed APD or CAPD submission is the
    treatment session; its cycles or exchanges are the numbered groups of its observations."""

    class Status(models.TextChoices):
        PENDING = "pending"  # being put together
        PROCESSING = "processing"  # photos are being read
        CONFIRM = "awaiting_confirmation"
        SUBMITTED = "submitted"
        CLARIFY = "clarification"
        REVIEWED = "reviewed"

    DRAFT = (Status.PENDING, Status.PROCESSING, Status.CONFIRM)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey("care.Patient", on_delete=models.PROTECT, related_name="submissions")
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    client_id = models.UUIDField(help_text="Chosen by the app. Sending it again returns the same submission.")
    kind = models.CharField(max_length=12, choices=FieldDefinition.Kind.choices)
    status = models.CharField(max_length=22, choices=Status.choices, default=Status.PENDING)
    comment = models.CharField(max_length=1000, blank=True)
    date = models.DateField(null=True)  # copied from the date field when confirmed; APD: the day it started
    uf_ml = models.IntegerField(null=True)  # worked out when confirmed; positive means fluid removed
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["sent_by", "client_id"], name="one_submission_per_client_id")]
        indexes = [models.Index(fields=["patient", "status", "date"]), models.Index(fields=["status", "confirmed_at"])]

    @property
    def is_draft(self):
        return self.status in self.DRAFT


class Photo(models.Model):
    class Category(models.TextChoices):
        APD_MACHINE = "apd_machine", "APD machine"
        CAPD_LOG = "capd_log", "CAPD log"
        BAG_LABEL = "bag_label", "Solution bag label"
        BLOOD_PRESSURE = "blood_pressure", "Blood pressure device"
        WEIGHT = "weight", "Weight device"
        TEMPERATURE = "temperature", "Temperature device"
        OTHER = "other", "Other supporting material"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="photos")
    category = models.CharField(max_length=15, choices=Category.choices)
    number = models.PositiveSmallIntegerField(default=1)  # bag labels: which exchange or bag it belongs to
    file = models.FileField(upload_to=private_path)  # exactly as sent
    view = models.FileField(upload_to=private_path)  # a clean copy for looking at
    content_type = models.CharField(max_length=20)
    size = models.PositiveIntegerField()
    fingerprint = models.CharField(max_length=64, db_index=True)  # SHA-256 of the original
    uploaded_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True)  # the files are gone under the retention policy

    class Meta:
        ordering = ["uploaded_at"]
        constraints = [
            models.UniqueConstraint(fields=["submission", "fingerprint"], name="same_photo_once_per_submission")
        ]


class Observation(models.Model):
    """One field of one submission: what the photo reader saw and what the person confirmed."""

    class Source(models.TextChoices):
        PHOTO = "photo"
        TYPED = "typed"

    class Status(models.TextChoices):
        UNCONFIRMED = "unconfirmed"
        CONFIRMED = "confirmed"
        CORRECTED = "corrected"  # corrected and confirmed

    class Flag(models.TextChoices):
        NONE = ""
        UNSURE = "unsure"  # read with low confidence
        UNREADABLE = "unreadable"
        DISAGREE = "photos_disagree"

    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="observations")
    field = models.ForeignKey(FieldDefinition, on_delete=models.PROTECT, related_name="+")
    number = models.PositiveSmallIntegerField(default=0)  # cycle, exchange or bag, from 1; 0 for the main part
    source = models.CharField(max_length=5, choices=Source.choices)
    raw_value = models.CharField(max_length=200, null=True)  # exactly as read; never changed
    photo = models.ForeignKey(Photo, null=True, on_delete=models.PROTECT, related_name="+")
    result = models.ForeignKey("reading.ReadingResult", null=True, on_delete=models.PROTECT, related_name="+")
    confidence = models.FloatField(null=True)
    flag = models.CharField(max_length=15, choices=Flag.choices, blank=True, default=Flag.NONE)
    checked = models.BooleanField(default=False)  # the person has looked at this flagged value
    value = models.CharField(max_length=200, blank=True)  # the current value, in its stored form
    unit = models.CharField(max_length=10, blank=True)
    observed_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=11, choices=Status.choices, default=Status.UNCONFIRMED)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    verified_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["number", "field__order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["submission", "field", "number"], name="one_observation_per_field")
        ]


class ObservationCorrection(models.Model):
    """An earlier value that a person replaced."""

    observation = models.ForeignKey(Observation, on_delete=models.CASCADE, related_name="corrections")
    old = models.CharField(max_length=200, blank=True)
    new = models.CharField(max_length=200, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Review(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.PROTECT, related_name="reviews")
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Clarification(models.Model):
    """A doctor's question about a submission, and the answer."""

    submission = models.ForeignKey(Submission, on_delete=models.PROTECT, related_name="clarifications")
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    question = models.CharField(max_length=1000)
    asked_at = models.DateTimeField(auto_now_add=True)
    answer = models.CharField(max_length=1000, blank=True)
    answered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    answered_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["submission"], condition=Q(answered_at=None), name="one_open_question_per_submission"
            )
        ]


class ClinicalNote(models.Model):
    """Written by a doctor, for the patient's doctors. The patient sees it only if it is shared."""

    patient = models.ForeignKey("care.Patient", on_delete=models.PROTECT, related_name="notes")
    submission = models.ForeignKey(Submission, null=True, on_delete=models.PROTECT, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    shared_with_patient = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class NoteVersion(models.Model):
    """The text of a note. An amendment adds a version; earlier ones stay readable."""

    note = models.ForeignKey(ClinicalNote, on_delete=models.PROTECT, related_name="versions")
    text = models.TextField(max_length=5000)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class TreatmentPlan(models.Model):
    """The prescribed treatment, as a doctor wrote it. The newest one counts; earlier ones stay."""

    patient = models.ForeignKey("care.Patient", on_delete=models.PROTECT, related_name="plans")
    treatment_type = models.CharField(max_length=4, choices=[("apd", "APD"), ("capd", "CAPD")])
    text = models.TextField(max_length=5000)
    starts_on = models.DateField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class RetentionPolicy(models.Model):
    """How long each kind of data is kept. Empty means for ever, which is the state until the
    responsible organization approves a period."""

    class Data(models.TextChoices):
        PHOTOS = "photos", "Original photos of confirmed submissions"
        DRAFTS = "drafts", "Submissions never confirmed"

    data = models.CharField(max_length=10, choices=Data.choices, unique=True)
    days = models.PositiveIntegerField(null=True, blank=True)
