"""Invitations, access requests and the patient's decisions about them."""

import secrets

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import User, keyed_hash
from audit.log import record
from config.errors import Conflict, Problem
from notifications.send import notify

from .models import Invitation, Relationship
from .policy import doctor_block

# No 0/O or 1/I/L, because people read codes out loud.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
S = Relationship.Status


def clean_code(text):
    return "".join(ch for ch in str(text).upper() if ch in CODE_ALPHABET)


def invite(patient, role, request=None):
    """Create a one-time code. Returned once; only its hash is stored."""
    code = "".join(secrets.choice(CODE_ALPHABET) for _i in range(10))
    invitation = Invitation.objects.create(
        patient=patient, role=role, code_hash=keyed_hash(code), expires_at=timezone.now() + settings.INVITATION_LIFE
    )
    record("invitation_create", request, resource=invitation, patient=patient, role=role)
    return invitation, f"{code[:5]}-{code[5:]}"


def cancel_invitation(invitation, request=None):
    if invitation.used_at is None and invitation.cancelled_at is None:
        invitation.cancelled_at = timezone.now()
        invitation.save(update_fields=["cancelled_at"])
        record("invitation_cancel", request, resource=invitation, patient=invitation.patient)


def _step(relationship, event, by, request, action):
    relationship.consents.create(event=event, by=by)
    record(action, request, actor=by, resource=relationship, patient=relationship.patient, role=relationship.role)


@transaction.atomic
def use_invitation(user, code, organization="", request=None):
    """A doctor or caregiver enters the patient's code. The patient still has to approve."""
    if user.role == User.Role.DOCTOR:
        block = doctor_block(user)
        if block:
            raise Problem(block, _("Your account cannot ask for access to patients yet."), 403)
        listed = user.doctor.organizations
        organization = organization or (listed[0] if len(listed) == 1 else "")
        if organization not in listed:
            raise Problem("which_organization", _("Say which of your organizations you are asking from."))
    else:
        organization = ""
    now = timezone.now()
    invitation = (
        Invitation.objects.select_for_update()
        .filter(code_hash=keyed_hash(clean_code(code)), role=user.role, used_at=None, cancelled_at=None)
        .filter(expires_at__gt=now, patient__user__status=User.Status.ACTIVE)
        .first()
    )
    if invitation is None:
        raise Problem("wrong_code", _("This code is wrong, used or too old. Ask the patient for a new one."))
    try:
        with transaction.atomic():
            relationship = Relationship.objects.create(
                patient=invitation.patient, member=user, role=user.role, organization=organization,
                expires_at=now + settings.ACCESS_REQUEST_LIFE,
            )
    except IntegrityError:
        raise Conflict("already_asked", _("You already have access to this patient, or asked for it."))
    invitation.used_at, invitation.used_by = now, user
    invitation.save(update_fields=["used_at", "used_by"])
    _step(relationship, "requested", user, request, "access_request")
    notify(relationship.patient.user, "access_requested", relationship)
    return relationship


@transaction.atomic
def decide(patient, relationship_id, approve, request=None, may_confirm=None):
    relationship = _locked(patient, relationship_id)
    if relationship.status != S.PENDING or relationship.expires_at <= timezone.now():
        raise Conflict("already_decided", _("This request is no longer waiting for an answer."))
    if approve and relationship.role == "doctor":
        # The doctor may have been suspended or rejected after asking.
        if doctor_block(relationship.member):
            raise Conflict("doctor_unavailable", _("This doctor cannot be approved at the moment."))
    relationship.status = S.ACTIVE if approve else S.DECLINED
    relationship.decided_at = timezone.now()
    if approve and may_confirm is not None and relationship.role == "caregiver":
        relationship.may_confirm = may_confirm
    relationship.save()
    event = "approved" if approve else "declined"
    _step(relationship, event, patient.user, request, f"access_{event}")
    notify(relationship.member, f"access_{event}", relationship)
    return relationship


@transaction.atomic
def revoke(patient, relationship_id, request=None):
    """The patient ends someone's access."""
    relationship = _locked(patient, relationship_id)
    if relationship.status != S.ACTIVE:
        raise Conflict("not_active", _("This access has already ended."))
    return _end(relationship, patient.user, request)


@transaction.atomic
def leave(user, relationship_id, request=None):
    """The doctor or caregiver gives up their own access."""
    relationship = (
        Relationship.objects.select_for_update().filter(pk=relationship_id, member=user, status__in=Relationship.OPEN)
    ).first()
    if relationship is None:
        raise Conflict("not_active", _("This access has already ended."))
    return _end(relationship, user, request)


def _locked(patient, relationship_id):
    relationship = Relationship.objects.select_for_update().filter(pk=relationship_id, patient=patient).first()
    if relationship is None:
        raise Problem("not_found", _("There is no such request."), 404)
    return relationship


def _end(relationship, by, request):
    relationship.status, relationship.ended_at = S.REVOKED, timezone.now()
    relationship.save(update_fields=["status", "ended_at"])
    _step(relationship, "revoked", by, request, "access_revoke")
    other = relationship.member if by.pk == relationship.patient.user_id else relationship.patient.user
    notify(other, "access_ended", relationship)
    return relationship


def end_all_relationships(user, request=None):
    """When an account closes."""
    if user.role == User.Role.PATIENT:
        links = Relationship.objects.filter(patient__user=user)
        user.patient.invitations.filter(used_at=None, cancelled_at=None).update(cancelled_at=timezone.now())
    else:
        links = Relationship.objects.filter(member=user)
    for relationship in links.filter(status__in=Relationship.OPEN).select_related("patient__user", "member"):
        _end(relationship, user, request)


def expire_old_requests():
    old = Relationship.objects.filter(status=S.PENDING, expires_at__lte=timezone.now())
    for relationship in old.select_related("patient"):
        if Relationship.objects.filter(pk=relationship.pk, status=S.PENDING).update(status=S.EXPIRED):
            _step(relationship, "expired", None, None, "access_expire")


@transaction.atomic
def update_patient(patient, changes, by, request=None):
    changed = [field for field, value in changes.items() if getattr(patient, field) != value]
    for field in changed:
        patient.changes.create(field=field, old=str(getattr(patient, field)), new=str(changes[field]), by=by)
        setattr(patient, field, changes[field])
    if changed:
        patient.save()
        record("patient_profile_change", request, resource=patient, patient=patient, fields=changed)
    return patient
