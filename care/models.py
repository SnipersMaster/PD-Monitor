from django.conf import settings
from django.db import models
from django.db.models import Q


class Patient(models.Model):
    """The person the health record is about. Kept apart from the login account, so that
    guardians or a change of login can be added later without touching the record."""

    class Treatment(models.TextChoices):
        APD = "apd", "APD"
        CAPD = "capd", "CAPD"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="patient"
    )
    name = models.CharField(max_length=120)
    birth_date = models.DateField()
    treatment_type = models.CharField(max_length=4, choices=Treatment.choices)
    cycler_model = models.CharField(max_length=80, blank=True)
    legal_hold = models.BooleanField(default=False)  # nothing of this patient's is ever deleted while set
    created_at = models.DateTimeField(auto_now_add=True)


class PatientChange(models.Model):
    """Earlier values of clinically important profile fields."""

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="changes")
    field = models.CharField(max_length=30)
    old = models.CharField(max_length=120, blank=True)
    new = models.CharField(max_length=120, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Invitation(models.Model):
    """A one-time code the patient gives to a doctor or caregiver. Only its hash is stored."""

    class Role(models.TextChoices):
        DOCTOR = "doctor"
        CAREGIVER = "caregiver"

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="invitations")
    role = models.CharField(max_length=10, choices=Role.choices)
    code_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)
    used_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    cancelled_at = models.DateTimeField(null=True)


class Relationship(models.Model):
    """One request by a doctor or caregiver, and what became of it. An ended relationship is
    never reopened: a new request makes a new row, so the history stays."""

    class Status(models.TextChoices):
        PENDING = "pending"
        ACTIVE = "active"
        DECLINED = "declined"
        REVOKED = "revoked"
        EXPIRED = "expired"

    OPEN = (Status.PENDING, Status.ACTIVE)

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="relationships")
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="relationships")
    role = models.CharField(max_length=10, choices=Invitation.Role.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # Only one scope exists today. It is stored so that narrower ones can be added.
    scope = models.CharField(max_length=20, default="full_record")
    organization = models.CharField(max_length=120, blank=True)  # which one the doctor asked from
    may_confirm = models.BooleanField(default=True)  # caregivers: may confirm values without the patient
    requested_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()  # of the request, not of the access
    decided_at = models.DateTimeField(null=True)
    ended_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "member"], condition=Q(status__in=["pending", "active"]), name="one_open_relationship"
            )
        ]


class ConsentRecord(models.Model):
    """Each step in a relationship: requested, approved, declined, revoked, expired."""

    relationship = models.ForeignKey(Relationship, on_delete=models.PROTECT, related_name="consents")
    event = models.CharField(max_length=20)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
