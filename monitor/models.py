import secrets
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

# No 0/O or 1/I/L, because patients read the code out loud.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "patient"
        DOCTOR = "doctor"

    # Blank for platform administrators, who have no access to patient records.
    role = models.CharField(max_length=10, choices=Role.choices, blank=True)
    display_name = models.CharField(max_length=40)
    # Patients only: what a doctor types to ask for access. It grants nothing by itself.
    code = models.CharField(max_length=6, unique=True, null=True, blank=True, editable=False)

    def save(self, *args, **kwargs):
        if self.role == self.Role.PATIENT and not self.code:
            self.code = new_code()
        super().save(*args, **kwargs)


class CareLink(models.Model):
    """Whether one doctor may see one patient's records. Only the patient can allow it."""

    class Status(models.TextChoices):
        PENDING = "pending"
        ACTIVE = "active"
        DECLINED = "declined"
        REVOKED = "revoked"

    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="doctor_links")
    doctor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="patient_links")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["patient", "doctor"], name="one_link_per_pair")]

    def set_status(self, status):
        self.status = status
        self.save()
        self.events.create(status=status)


class CareLinkEvent(models.Model):
    link = models.ForeignKey(CareLink, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=10, choices=CareLink.Status.choices)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class RecordQuerySet(models.QuerySet):
    def visible_to(self, user):
        """The one rule for who may read a record. Every record query goes through it."""
        if user.role == User.Role.PATIENT:
            return self.filter(patient=user)
        if user.role == User.Role.DOCTOR:
            allowed = CareLink.objects.filter(doctor=user, status=CareLink.Status.ACTIVE)
            return self.filter(patient__in=allowed.values("patient"), patient__is_active=True)
        return self.none()


def photo_path(record, filename):
    return uuid.uuid4().hex


class Record(models.Model):
    """One submission by a patient. The readings and photo never change once sent."""

    class Kind(models.TextChoices):
        CAPD = "capd"
        APD = "apd"
        VITALS = "vitals"

    class How(models.TextChoices):
        LIVE = "live", "read from the photo"
        PREPARED = "prepared", "practice photo with prepared values"
        TYPED = "typed", "typed in"

    class Digits(models.TextChoices):
        WESTERN = "western"
        ARABIC = "arabic"

    class Status(models.TextChoices):
        SENT = "sent"
        REVIEWED = "reviewed"
        QUESTION = "question"
        ANSWERED = "answered"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="records")
    # Chosen by the app, so that sending again after a lost connection adds no duplicate.
    client_id = models.UUIDField(null=True, blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    how = models.CharField(max_length=10, choices=How.choices)
    digits = models.CharField(max_length=10, choices=Digits.choices, default=Digits.WESTERN)
    date = models.DateField()
    comment = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SENT)
    photo = models.FileField(upload_to=photo_path, blank=True)
    photo_type = models.CharField(max_length=20, blank=True)
    # Test measures: time from photo to sending, and how easy the patient found it.
    seconds = models.PositiveIntegerField(null=True, blank=True)
    ease = models.SmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = RecordQuerySet.as_manager()

    class Meta:
        ordering = ["-date", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["patient", "client_id"], name="one_record_per_client_id")]

    def values(self):
        return {(r.group, r.key): r.value for r in self.readings.all() if r.value}


class Reading(models.Model):
    """One field: what was read from the photo, and what the patient confirmed."""

    class State(models.TextChoices):
        CLEAR = "clear"
        UNSURE = "unsure"
        UNREADABLE = "unreadable"
        ABSENT = "absent"

    record = models.ForeignKey(Record, on_delete=models.CASCADE, related_name="readings")
    group = models.PositiveSmallIntegerField(null=True, blank=True)  # CAPD exchange number, from 0
    key = models.CharField(max_length=20)
    raw = models.CharField(max_length=200, null=True, blank=True)  # null: nothing was read
    state = models.CharField(max_length=10, choices=State.choices)
    value = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["record", "group", "key"], name="one_reading_per_exchange_field"),
            models.UniqueConstraint(
                fields=["record", "key"], condition=models.Q(group=None), name="one_reading_per_record_field"
            ),
        ]


class Message(models.Model):
    """A doctor's review or question, or the patient's answer. Kept in full, never edited."""

    class Type(models.TextChoices):
        REVIEWED = "reviewed"  # its text is the doctor's note, if any
        QUESTION = "question"
        ANSWER = "answer"

    record = models.ForeignKey(Record, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    author_name = models.CharField(max_length=40)
    type = models.CharField(max_length=10, choices=Type.choices)
    text = models.CharField(max_length=500, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class AccessEvent(models.Model):
    """Each time a doctor opens something of a patient's."""

    doctor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    doctor_name = models.CharField(max_length=40)
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="access_events")
    action = models.CharField(max_length=20)
    record = models.ForeignKey(Record, null=True, on_delete=models.CASCADE, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
