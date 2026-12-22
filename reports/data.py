"""Histories, trends and counts. Trends use confirmed values only."""

from datetime import datetime, time, timedelta
from statistics import median

from django.conf import settings
from django.db.models import Count, Max, Q, Sum
from django.utils import timezone

from accounts.models import DoctorProfile, User
from audit.models import AuditLog, SystemEvent
from care.models import Relationship
from notifications.models import Delivery
from reading.models import ReadingJob, ReadingResult
from records.models import Observation, Photo, Submission

SENT = Q(confirmed_at__isnull=False)
MEASURES = {"body_weight": "weight", "body_temperature": "temperature"}


def confirmed_submissions(patient, since=None, until=None):
    found = patient.submissions.filter(SENT)
    if since:
        found = found.filter(date__gte=since)
    if until:
        found = found.filter(date__lte=until)
    return found


def trends(patient, since=None, until=None):
    """Points for charts, oldest first. When a day was sent twice, the newest counts."""
    sent = confirmed_submissions(patient, since, until)
    uf = {}
    for day, amount, kind, pk in (
        sent.filter(uf_ml__isnull=False).order_by("date", "confirmed_at").values_list("date", "uf_ml", "kind", "pk")
    ):
        uf[day] = {"date": day, "ml": amount, "kind": kind, "submission": pk}
    out = {"ultrafiltration": list(uf.values()), "blood_pressure": [], "weight": [], "temperature": []}
    pressures = {}
    observations = Observation.objects.filter(
        submission__in=sent, field__key__in=[*MEASURES, "bp_systolic", "bp_diastolic"]
    ).exclude(value="").exclude(status="unconfirmed").select_related("field").order_by("observed_at", "id")
    for o in observations:
        if o.field.key in MEASURES:
            out[MEASURES[o.field.key]].append({"at": o.observed_at, "value": float(o.value), "submission": o.submission_id})
        else:
            pair = pressures.setdefault(o.submission_id, {"at": o.observed_at, "submission": o.submission_id})
            pair["systolic" if o.field.key == "bp_systolic" else "diastolic"] = int(o.value)
    out["blood_pressure"] = [p for p in pressures.values() if "systolic" in p and "diastolic" in p]
    return out


EXPORT_HEADER = ["date", "record", "record_status", "part", "number", "field", "value", "unit", "read_from_photo",
                 "how", "confirmed_by_role", "confirmed_at", "reviewed_at"]


def export_rows(patient, since=None, until=None):
    """Every confirmed value, one per line, with where it came from."""
    observations = Observation.objects.filter(submission__in=confirmed_submissions(patient, since, until))
    for o in observations.select_related("field", "submission", "verified_by").order_by(
        "submission__date", "submission__confirmed_at", "field__part", "number", "field__order"
    ):
        sub = o.submission
        yield [sub.date, sub.get_kind_display(), sub.status, o.field.part, o.number or "", o.field.label_en, o.value,
               o.unit, o.raw_value or "", o.source if o.status == "confirmed" else o.status,
               o.verified_by.role if o.verified_by else "", _local(o.verified_at), _local(sub.reviewed_at)]


def _local(moment):
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M") if moment else ""


def safe_cell(value):
    """Stop a spreadsheet from running a patient's text as a formula. Negative numbers stay numbers."""
    text = str(value if value is not None else "")
    if text.startswith(tuple("=+-@\t\r")) and not text.lstrip("+-").replace(".", "", 1).isdigit():
        return "'" + text
    return text


# ---- Waiting time ----


def review_due(confirmed_at):
    """The end of the last working day of the review target. A target only: nothing is escalated."""
    day, left = timezone.localtime(confirmed_at).date(), settings.REVIEW_TARGET_WORKING_DAYS
    while left:
        day += timedelta(days=1)
        if day.weekday() not in settings.WEEKEND_DAYS:
            left -= 1
    return datetime.combine(day, time.max, timezone.get_current_timezone())


def working_hours_label(confirmed_at):
    waited = timezone.now() - confirmed_at
    return f"{waited.days} d" if waited.days else f"{int(waited.total_seconds() // 3600)} h"


# ---- Counts for the people who run the platform. No names, no readings. ----


def reading_stats(days=30):
    since = timezone.now() - timedelta(days=days)
    jobs = dict(ReadingJob.objects.filter(queued_at__gte=since).values_list("status").annotate(n=Count("id")).order_by())
    settled = jobs.get("done", 0) + jobs.get("failed", 0)
    fields = []
    confirmed = Observation.objects.filter(
        source="photo", verified_at__gte=since, raw_value__isnull=False
    ).exclude(status="unconfirmed")
    for row in confirmed.values("photo__category", "field__label_en").annotate(
        read=Count("id"), right=Count("id", filter=Q(status="confirmed") & ~Q(value="")),
        flagged=Count("id", filter=~Q(flag="")),
        wrong_unflagged=Count("id", filter=Q(status="corrected", flag="")),
    ).order_by("photo__category", "field__label_en"):
        row["category"] = Photo.Category(row.pop("photo__category")).label
        row["field"] = row.pop("field__label_en")
        row["right_percent"] = round(100 * row["right"] / row["read"])
        fields.append(row)
    seconds = list(ReadingResult.objects.filter(at__gte=since).values_list("seconds", flat=True)[:5000])
    return {
        "done": jobs.get("done", 0), "failed": jobs.get("failed", 0),
        "waiting": jobs.get("queued", 0) + jobs.get("running", 0),
        "failed_percent": round(100 * jobs.get("failed", 0) / settled) if settled else None,
        "median_seconds": round(median(seconds), 1) if seconds else None,
        "fields": fields,
    }


def oldest_waiting_photo():
    job = ReadingJob.objects.filter(status__in=["queued", "running"]).order_by("queued_at").first()
    return (timezone.now() - job.queued_at).total_seconds() if job else 0


def last_backup():
    return SystemEvent.objects.filter(kind__in=["backup_done", "backup_failed"]).first()


def overview():
    week = timezone.now() - timedelta(days=7)
    count = lambda queryset: queryset.count()  # noqa: E731
    by_status = dict(Submission.objects.values_list("status").annotate(n=Count("id")).order_by())
    return {
        "patients": count(User.objects.filter(role="patient", status="active")),
        "caregivers": count(User.objects.filter(role="caregiver", status="active")),
        "doctors_verified": count(DoctorProfile.objects.filter(verification="verified", user__status="active")),
        "doctors_waiting": count(DoctorProfile.objects.filter(
            Q(verification="pending") | Q(changed_since_verified=True), user__status="active")),
        "access_requests_waiting": count(Relationship.objects.filter(status="pending")),
        "sent_this_week": count(Submission.objects.filter(confirmed_at__gte=week)),
        "waiting_for_patient": by_status.get("awaiting_confirmation", 0),
        "waiting_for_review": by_status.get("submitted", 0),
        "questions_open": by_status.get("clarification", 0),
        "photo_bytes": Photo.objects.filter(deleted_at=None).aggregate(n=Sum("size"))["n"] or 0,
        "photo_count": count(Photo.objects.filter(deleted_at=None)),
        "deliveries_failed": count(Delivery.objects.filter(status="failed", created_at__gte=week)),
        "refused_this_week": count(AuditLog.objects.filter(outcome="denied", at__gte=week)),
        "failed_sign_ins_this_week": count(AuditLog.objects.filter(action="sign_in", outcome="failed", at__gte=week)),
    }


def doctor_workload():
    """Per doctor: patients, and submissions reviewed in 30 days. This counts work; it does not measure quality."""
    since = timezone.now() - timedelta(days=30)
    doctors = User.objects.filter(role="doctor", status="active", doctor__verification="verified")
    patients = dict(Relationship.objects.filter(role="doctor", status="active").values_list("member")
                    .annotate(n=Count("id")).order_by())
    reviews = dict(Submission.objects.filter(reviewed_at__gte=since).values_list("reviewed_by")
                   .annotate(n=Count("id")).order_by())
    return [{"name": d.doctor.legal_name, "patients": patients.get(d.pk, 0), "reviewed": reviews.get(d.pk, 0)}
            for d in doctors.select_related("doctor").order_by("doctor__legal_name")]


def patient_rows(patients):
    """What the doctor's list shows for each patient, newest submission first."""
    rows = patients.annotate(
        last_sent=Max("submissions__confirmed_at"),
        to_review=Count("submissions", filter=Q(submissions__status="submitted"), distinct=True),
        questions=Count("submissions", filter=Q(submissions__status="clarification"), distinct=True),
    )
    return sorted(rows, key=lambda p: (p.last_sent is not None, p.last_sent or p.created_at), reverse=True)
