"""The life of a submission: photos in, values read, values checked by a person, sent, reviewed."""

import hashlib
import io
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from PIL import Image

from accounts.files import check_image
from accounts.models import User
from audit.log import record
from care.models import Relationship
from care.policy import doctor_block, may_confirm, patients_to_submit_for
from config.errors import Conflict, Problem
from notifications.send import notify

from . import values as v
from .models import FieldDefinition, Observation, Photo, Submission

S = Submission.Status
F = Observation.Flag
DATE_FIELD = {"apd": "apd_date", "capd": "capd_date", "measurement": "measured_on"}
MAX_PHOTOS = 12
MAX_GROUPS = 12
VIEW_SIZE = 2400


def allowed_fields(kind):
    """An APD or CAPD submission may also carry blood pressure, weight and temperature."""
    return {f.key: f for f in FieldDefinition.objects.filter(kind__in={kind, "measurement"}, active=True)}


def locked(submission):
    return Submission.objects.select_for_update(of=("self",)).select_related("patient__user", "sent_by").get(pk=submission.pk)


# ---- Putting it together ----


def start(user, client_id, kind, patient_id=None, comment="", request=None):
    """Begin a submission. The same client_id gives back the first one, so retries are safe."""
    patients = patients_to_submit_for(user)
    patient = patients.filter(pk=patient_id).first() if patient_id else patients.first() if patients.count() == 1 else None
    if patient is None:
        raise Problem("which_patient", _("Say which patient this is for. You can only send for people who allow it."))
    try:
        with transaction.atomic():
            submission = Submission.objects.create(
                patient=patient, sent_by=user, client_id=client_id, kind=kind, comment=comment
            )
    except IntegrityError:
        submission = Submission.objects.get(sent_by=user, client_id=client_id)
        if submission.patient_id != patient.pk or submission.kind != kind:
            raise Conflict("client_id_used", _("This submission was already started with other details."))
        return submission, False
    record("submission_start", request, resource=submission, patient=patient, kind=kind)
    return submission, True


def add_photo(submission, category, upload, number=1, request=None):
    content_type, picture = check_image(upload)
    fingerprint = hashlib.file_digest(upload.file if hasattr(upload, "file") else upload, "sha256").hexdigest()
    upload.seek(0)
    picture.thumbnail((VIEW_SIZE, VIEW_SIZE), Image.Resampling.LANCZOS)
    clean = io.BytesIO()
    picture.convert("RGB").save(clean, "JPEG", quality=88)
    with transaction.atomic():
        submission = locked(submission)
        if submission.status != S.PENDING:
            raise Conflict("not_open", _("Photos can only be added before they are read."))
        same = submission.photos.filter(fingerprint=fingerprint).first()
        if same:
            return same, False
        if submission.photos.count() >= MAX_PHOTOS:
            raise Problem("too_many_photos", _("This submission has too many photos."))
        photo = Photo(
            submission=submission, category=category, number=number, content_type=content_type,
            size=upload.size, fingerprint=fingerprint,
        )
        photo.file.save("original", upload, save=False)
        photo.view.save("view", ContentFile(clean.getvalue()), save=False)
        photo.save()
    record("photo_upload", request, resource=photo, patient=submission.patient)
    return photo, True


def finish_photos(submission, request=None):
    """All photos are in: read them, or go straight to typing when there is nothing to read."""
    from reading.services import queue

    with transaction.atomic():
        submission = locked(submission)
        if submission.status != S.PENDING:
            return submission  # sent again after a lost answer
        photos = [p for p in submission.photos.all() if p.category != Photo.Category.OTHER]
        submission.status = S.PROCESSING if photos else S.CONFIRM
        submission.save(update_fields=["status"])
        for photo in photos:
            queue(photo)
    submission.refresh_from_db()
    return submission


def reading_finished(submission):
    """Called when a photo has been read or given up on. The last one opens the check."""
    submission = locked(submission)
    if submission.status == S.PROCESSING and not submission.photos.filter(jobs__status__in=["queued", "running"]).exists():
        submission.status = S.CONFIRM
        submission.save(update_fields=["status"])
        notify(submission.sent_by, "ready_to_check", submission)


@transaction.atomic
def discard(submission, request=None):
    """Remove something that was never sent. A sent submission can only be corrected."""
    from reading.models import ReadingResult

    submission = locked(submission)
    if not submission.is_draft:
        raise Conflict("already_sent", _("This was already sent and cannot be removed."))
    record("submission_discard", request, resource=submission, patient=submission.patient)
    remove_files(submission.photos.all())
    submission.observations.all().delete()
    ReadingResult.objects.filter(photo__submission=submission).delete()
    submission.delete()


def remove_files(photos):
    names = [(f.storage, f.name) for p in photos for f in (p.file, p.view) if f]
    transaction.on_commit(lambda: [storage.delete(name) for storage, name in names])


# ---- Values ----


def apply_result(result):
    """Add what one photo showed. These stay unconfirmed until a person confirms them."""
    submission, photo = result.photo.submission, result.photo
    fields, least = allowed_fields(submission.kind), result.profile_min_confidence
    for item in result.fields:
        key = f"{submission.kind}_{item['key']}" if photo.category == "bag_label" else item["key"]
        field = fields.get(key)
        if field is None:
            continue
        number = 0 if field.part == "main" else photo.number if photo.category == "bag_label" else item["number"]
        raw, confidence = item["raw"], item["confidence"]
        try:
            value = v.normalise(field, raw)
        except ValueError:
            value = ""
        # A value that cannot be used is left empty. Nothing is guessed.
        flag = F.UNREADABLE if not value else F.UNSURE if confidence < least else F.NONE
        found, created = Observation.objects.get_or_create(
            submission=submission, field=field, number=number,
            defaults=dict(source="photo", raw_value=raw, photo=photo, result=result, confidence=confidence,
                          flag=flag, value=value, unit=field.unit, entered_by=submission.sent_by),
        )
        if not created and found.source == "photo" and value and value != found.value and found.photo_id != photo.pk:
            if found.value:
                found.flag = F.DISAGREE
                found.save(update_fields=["flag"])
            else:  # the earlier photo showed nothing usable here
                found.raw_value, found.photo, found.result = raw, photo, result
                found.confidence, found.flag, found.value = confidence, flag, value
                found.save()


@transaction.atomic
def save_values(submission, items, user, request=None, comment=None):
    """Store what the person typed or ticked. `items`: {key, number, value, checked}.
    Every replaced value is kept as a correction."""
    submission = locked(submission)
    _must_be_editable(submission, user)
    fields, errors = allowed_fields(submission.kind), {}
    existing = {(o.field.key, o.number): o for o in submission.observations.select_related("field")}
    changed = 0
    for item in items:
        key, number = item["key"], item.get("number", 0)
        where = f"{key}:{number}" if number else key
        field = fields.get(key)
        if field is None or (field.part == "main") != (number == 0) or number > MAX_GROUPS:
            errors[where] = _("This field does not belong here.")
            continue
        observation = existing.get((key, number))
        if "value" in item:
            try:
                value = v.normalise(field, item["value"])
            except ValueError as error:
                errors[where] = str(error)
                continue
            if observation is None:
                if value or item.get("checked"):
                    existing[key, number] = Observation.objects.create(
                        submission=submission, field=field, number=number, source="typed", value=value,
                        unit=field.unit, entered_by=user, checked=True,
                    )
                    changed += 1
                continue
            if value != observation.value:
                observation.corrections.create(old=observation.value, new=value, by=user)
                observation.value, observation.checked, observation.status = value, True, "unconfirmed"
                observation.save(update_fields=["value", "checked", "status"])
                changed += 1
        if observation and item.get("checked") and not observation.checked:
            observation.checked = True
            observation.save(update_fields=["checked"])
    if comment is not None and submission.status == S.CONFIRM:
        submission.comment = comment
        submission.save(update_fields=["comment"])
    if errors:
        raise Problem("bad_values", _("Some values cannot be used."), fields=errors)
    if changed:
        record("values_change", request, actor=user, resource=submission, patient=submission.patient, count=changed)
    return submission


@transaction.atomic
def remove_group(submission, part, number, user, request=None):
    """Take out an exchange, cycle or bag that is not real, such as a misread empty line."""
    submission = locked(submission)
    _must_be_editable(submission, user)
    if submission.status != S.CONFIRM:
        raise Conflict("already_sent", _("This was already sent and cannot be removed."))
    submission.observations.filter(field__part=part, number=number).delete()
    record("group_remove", request, actor=user, resource=submission, patient=submission.patient, part=part)
    return submission


def _must_be_editable(submission, user):
    if submission.status not in (S.CONFIRM, S.CLARIFY):
        raise Conflict("not_open", _("These values cannot be changed now."))


def groups_of(observations):
    """{part: {number: {key: value}}} for the values that are filled in."""
    groups = defaultdict(lambda: defaultdict(dict))
    for o in observations:
        if o.value:
            groups[o.field.part][o.number][o.field.key] = o.value
    return groups


def find_problems(submission, observations):
    """What must be fixed before sending (`missing`), and what only deserves a second look (`warnings`)."""
    fields = allowed_fields(submission.kind)
    by_place = {(o.field.key, o.number): o for o in observations}
    groups = groups_of(observations)
    missing, warnings = [], []

    for o in observations:
        if o.flag and not o.checked:
            missing.append({"key": o.field.key, "number": o.number, "reason": "not_checked"})

    date_key = DATE_FIELD[submission.kind]
    day = groups["main"][0].get(date_key)
    if not day:
        missing.append({"key": date_key, "number": 0, "reason": "required"})
    elif day > timezone.localdate().isoformat():
        missing.append({"key": date_key, "number": 0, "reason": "in_the_future"})

    for field in fields.values():
        if not field.required or field.key == date_key or field.kind != submission.kind:
            continue
        numbers = [0] if field.part == "main" else sorted(groups[field.part]) or ([1] if field.part == "exchange" else [])
        for number in numbers:
            o = by_place.get((field.key, number))
            # Left empty on purpose ("I don't know") is accepted, so that nobody has to invent a number.
            if o is None or (not o.value and not o.checked):
                missing.append({"key": field.key, "number": number, "reason": "required"})

    main = groups["main"][0]
    if bool(main.get("bp_systolic")) != bool(main.get("bp_diastolic")):
        warnings.append({"code": "half_blood_pressure"})
    if submission.kind == "measurement" and not any(k not in ("measured_on", "measured_at") for k in main):
        missing.append({"key": "bp_systolic", "number": 0, "reason": "no_reading"})
    for o in observations:
        if o.value and o.field.type in ("integer", "decimal", "signed", "duration"):
            number = Decimal(o.value)
            if (o.field.low is not None and number < o.field.low) or (o.field.high is not None and number > o.field.high):
                warnings.append({"code": "out_of_range", "key": o.field.key, "number": o.number})
    for part, keys in (("exchange", ("capd_fill_volume", "capd_drain_volume", "capd_uf")),
                       ("cycle", ("cycle_fill_volume", "cycle_drain_volume", "cycle_uf"))):
        for number, worked_out, written in v.uf_mismatches(groups[part], *keys):
            warnings.append({"code": "uf_mismatch", "key": keys[2], "number": number,
                             "worked_out": worked_out, "written": written})
    if day and submission.kind != "measurement":
        others = Submission.objects.filter(patient=submission.patient, kind=submission.kind, date=day)
        if others.exclude(pk=submission.pk).exclude(status__in=Submission.DRAFT).exists():
            warnings.append({"code": "same_day_already_sent"})
    seen = submission.photos.values("fingerprint")
    if Photo.objects.filter(submission__patient=submission.patient, fingerprint__in=seen).exclude(
        submission=submission
    ).exclude(submission__status__in=Submission.DRAFT).exists():
        warnings.append({"code": "photo_already_sent"})
    return missing, warnings


@transaction.atomic
def confirm(submission, user, warnings_seen=False, request=None):
    """The person confirms every value. This is the only way a value becomes a confirmed reading."""
    submission = locked(submission)
    _must_be_editable(submission, user)
    if not may_confirm(user, submission):
        raise Problem("patient_must_confirm", _("The patient has to confirm these values."), 403)
    observations = list(submission.observations.select_related("field"))
    missing, warnings = find_problems(submission, observations)
    if missing:
        raise Problem("not_complete", _("Some values still need your attention."), missing=missing)
    if warnings and not warnings_seen:
        raise Conflict("look_again", _("Please look at these values once more. You can still send them."),
                       warnings=warnings)

    now, first = timezone.now(), submission.confirmed_at is None
    groups = groups_of(observations)
    submission.date = datetime.fromisoformat(groups["main"][0][DATE_FIELD[submission.kind]]).date()
    submission.uf_ml = None
    if submission.kind == "capd":
        submission.uf_ml = v.capd_ultrafiltration(groups["exchange"].values())
    elif submission.kind == "apd":
        total = groups["main"][0].get("apd_uf_total")
        submission.uf_ml = int(total) if total else None
    times = observed_times(submission, groups)
    for o in observations:
        if o.status == "unconfirmed":
            o.status = "corrected" if o.source == "photo" and _was_corrected(o) else "confirmed"
            o.verified_by, o.verified_at = user, now
        o.observed_at = times(o)
    Observation.objects.bulk_update(observations, ["status", "verified_by", "verified_at", "observed_at"])
    if first:
        submission.confirmed_at, submission.confirmed_by = now, user
        submission.status = S.SUBMITTED
    submission.save()
    record("submission_confirm", request, actor=user, resource=submission, patient=submission.patient)
    if first:
        for doctor in active_doctors(submission.patient):
            notify(doctor, "submission_sent", submission)
    return submission


def _was_corrected(observation):
    try:
        return v.normalise(observation.field, observation.raw_value) != observation.value
    except ValueError:
        return True


def observed_times(submission, groups):
    """When each value was measured, as far as the times given allow."""
    zone, noon = timezone.get_current_timezone(), datetime.min.replace(hour=12).time()

    def at(day, text, after=None):
        moment = datetime.combine(day, datetime.strptime(text, "%H:%M").time() if text else noon, zone)
        # An overnight treatment ends on the next day.
        return moment + timedelta(days=1) if after and text and moment <= after else moment

    main = groups["main"][0]
    start = at(submission.date, main.get("apd_start")) if submission.kind == "apd" else None

    def when(o):
        if o.field.kind == "measurement":
            day = main.get("measured_on")
            return at(datetime.fromisoformat(day).date() if day else submission.date, main.get("measured_at"))
        if submission.kind == "apd":
            return at(submission.date, main["apd_end"], start) if main.get("apd_end") else start
        values = groups["exchange"].get(o.number, {})
        filled = at(submission.date, values.get("capd_fill_time"))
        if o.field.key in ("capd_drain_time", "capd_drain_volume", "capd_uf", "capd_appearance") and values.get("capd_drain_time"):
            return at(submission.date, values["capd_drain_time"], filled if values.get("capd_fill_time") else None)
        return filled

    return when


def active_doctors(patient):
    links = Relationship.objects.filter(patient=patient, role="doctor", status="active").select_related("member")
    return [link.member for link in links if doctor_block(link.member) is None]


# ---- Review ----


def _must_be_sent(submission):
    if submission.is_draft:
        raise Conflict("not_sent", _("The patient has not confirmed this yet."))


@transaction.atomic
def review(submission, doctor, request=None):
    submission = locked(submission)
    _must_be_sent(submission)
    if submission.status == S.CLARIFY:
        raise Conflict("question_open", _("A question to the patient is still open."))
    submission.reviews.create(doctor=doctor)
    submission.status, submission.reviewed_by, submission.reviewed_at = S.REVIEWED, doctor, timezone.now()
    submission.save(update_fields=["status", "reviewed_by", "reviewed_at"])
    record("submission_review", request, resource=submission, patient=submission.patient)
    notify(submission.sent_by, "submission_reviewed", submission)
    return submission


@transaction.atomic
def ask(submission, doctor, question, request=None):
    submission = locked(submission)
    _must_be_sent(submission)
    if submission.status == S.CLARIFY:
        raise Conflict("question_open", _("A question to the patient is still open."))
    submission.clarifications.create(doctor=doctor, question=question)
    submission.status = S.CLARIFY
    submission.save(update_fields=["status"])
    record("question_ask", request, resource=submission, patient=submission.patient)
    notify(submission.patient.user, "question_asked", submission)
    if submission.sent_by_id != submission.patient.user_id:
        notify(submission.sent_by, "question_asked", submission)
    return submission


@transaction.atomic
def answer(submission, user, text, request=None):
    """Answer the open question. Changed values must be confirmed again first."""
    submission = locked(submission)
    question = submission.clarifications.filter(answered_at=None).first()
    if question is None:
        raise Conflict("no_question", _("There is no open question."))
    if submission.observations.filter(status="unconfirmed").exists():
        raise Conflict("not_confirmed", _("Confirm your changed values first."))
    question.answer, question.answered_by, question.answered_at = text, user, timezone.now()
    question.save()
    submission.status = S.SUBMITTED
    submission.save(update_fields=["status"])
    record("question_answer", request, resource=submission, patient=submission.patient)
    if doctor_block(question.doctor) is None:
        notify(question.doctor, "question_answered", submission)
    return submission


@transaction.atomic
def add_note(patient, doctor, text, submission=None, shared=False, request=None):
    note = patient.notes.create(author=doctor, submission=submission, shared_with_patient=shared)
    note.versions.create(text=text)
    record("note_add", request, resource=note, patient=patient)
    return note


@transaction.atomic
def amend_note(note, doctor, text, shared=None, request=None):
    if note.author_id != doctor.pk:
        raise Problem("not_yours", _("Only the author can change a note."), 403)
    note.versions.create(text=text)
    if shared is not None and shared != note.shared_with_patient:
        note.shared_with_patient = shared
        note.save(update_fields=["shared_with_patient"])
    record("note_amend", request, resource=note, patient=note.patient)
    return note


def add_plan(patient, doctor, request=None, **fields):
    plan = patient.plans.create(author=doctor, **fields)
    record("plan_add", request, resource=plan, patient=patient)
    return plan


def visible_notes(user, patient):
    notes = patient.notes.select_related("author__doctor").prefetch_related("versions")
    return notes if user.role == User.Role.DOCTOR else notes.filter(shared_with_patient=True)
