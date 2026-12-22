"""The one place that decides who may see a patient's data.

Nothing here is cached: each request asks the database again, so a revocation, a
suspension or an expired license counts from the next request on.
"""

from django.conf import settings
from django.http import Http404
from django.utils import timezone

from accounts.models import DoctorProfile, User
from audit.log import record

from .models import Patient, Relationship


def doctor_block(user):
    """Why this doctor may not see any patient data, or None when they may."""
    if user.role != User.Role.DOCTOR or not user.is_active:
        return "not_a_doctor"
    # Read afresh, because the user object may have been loaded before an administrator's decision.
    profile = DoctorProfile.objects.get(user=user)
    if profile.verification != DoctorProfile.Verification.VERIFIED:
        return "not_verified"
    if profile.license_expires_on is None or profile.license_expires_on < timezone.localdate():
        return "license_expired"
    if settings.DOCTOR_MFA_REQUIRED and not user.mfa_enabled:
        return "mfa_required"
    return None


def patients_of(user):
    """Patients whose whole record this person may read."""
    # An account that is suspended or closed is not shown, though its records are kept.
    patients = Patient.objects.filter(user__status=User.Status.ACTIVE)
    if user.role == User.Role.PATIENT:
        return patients.filter(user=user)
    if user.role == User.Role.DOCTOR and doctor_block(user) is None:
        active = Relationship.objects.filter(member=user, role="doctor", status=Relationship.Status.ACTIVE)
        return patients.filter(pk__in=active.values("patient"))
    return patients.none()  # caregivers see single submissions; administrators and operators see nothing


def patients_to_submit_for(user):
    """Patients this person may send readings for."""
    if user.role == User.Role.PATIENT:
        return patients_of(user)
    return Patient.objects.filter(user__status=User.Status.ACTIVE, pk__in=caregiver_links(user).values("patient"))


def caregiver_links(user):
    if user.role != User.Role.CAREGIVER:
        return Relationship.objects.none()
    return Relationship.objects.filter(member=user, role="caregiver", status=Relationship.Status.ACTIVE)


def submissions_of(user):
    """Submissions this person may read. A caregiver sees only those they sent, while the link is active."""
    from records.models import Submission

    if user.role == User.Role.CAREGIVER:
        return Submission.objects.filter(sent_by=user, patient__in=patients_to_submit_for(user))
    return Submission.objects.filter(patient__in=patients_of(user))


def may_confirm(user, submission):
    if user.role == User.Role.PATIENT:
        return submission.patient.user_id == user.pk
    return (
        submission.sent_by_id == user.pk
        and caregiver_links(user).filter(patient=submission.patient_id, may_confirm=True).exists()
    )


def get_allowed(queryset, request, action, resource_type, **lookup):
    """Fetch one object from an already limited queryset. A refusal looks like "not found"
    and is written to the audit log."""
    found = queryset.filter(**lookup).first()
    if found is None:
        record(action, request, outcome="denied", kind=resource_type, asked_for=str(next(iter(lookup.values()))))
        raise Http404
    return found
