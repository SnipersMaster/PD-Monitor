"""The administrator's and operator's pages. They never show a reading, a photo or a note."""

import json
import shutil

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from accounts import services as accounts
from accounts.forms import DocumentForm
from accounts.models import DoctorDocument, DoctorProfile, User
from audit.log import record
from audit.models import AuditLog, SystemEvent
from config.web import role_required, submitted, tried
from dashboard.views import page
from reading.models import ExtractionProfile
from records.models import FieldDefinition, RetentionPolicy
from reports import data
from reports.views import csv_response

from . import forms

admin_only = role_required("admin")
staff = role_required("admin", "operator")


@staff
def overview(request):
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    disk = shutil.disk_usage(settings.MEDIA_ROOT)
    return render(request, "console/overview.html", {
        "active": "overview", "counts": data.overview(), "reading": data.reading_stats(),
        "oldest_wait": int(data.oldest_waiting_photo() // 60), "backup": data.last_backup(),
        "disk_free": disk.free, "disk_percent": round(100 * disk.used / disk.total),
        "events": SystemEvent.objects.exclude(severity="info")[:8],
        "workload": data.doctor_workload() if request.user.role == "admin" else None,
    })


# ---- Doctors ----


@admin_only
def doctors(request):
    state = request.GET.get("state", "waiting")
    found = DoctorProfile.objects.select_related("user").exclude(user__status="closed")
    if state == "waiting":
        found = found.filter(Q(verification="pending") | Q(changed_since_verified=True)).order_by("pk")
    elif state == "expired":
        found = found.filter(verification="verified", license_expires_on__lt=timezone.localdate()).order_by("pk")
    else:
        found = found.order_by("legal_name")
    return render(request, "console/doctors.html", {"active": "doctors", "rows": page(request, found), "state": state})


@admin_only
def doctor(request, pk):
    profile = get_object_or_404(DoctorProfile.objects.select_related("user"), pk=pk)
    form = submitted(forms.DecisionForm, request)
    if request.method == "POST" and form.is_valid():
        if tried(request, accounts.decide_doctor, profile, request.user, **form.cleaned_data, request=request, form=form,
                 success=_("Your decision is saved and the doctor has been told.")):
            return redirect("console:doctors")
        profile.refresh_from_db()
    if request.method == "GET":
        record("doctor_open", request, resource=profile)
    others = DoctorProfile.objects.filter(registration_number__iexact=profile.registration_number).exclude(
        pk=profile.pk).exclude(user__status="closed")
    documents = [(d.pk, DocumentForm.KINDS[d.kind], d.uploaded_at) for d in profile.documents.all()]
    return render(request, "console/doctor.html", {
        "active": "doctors", "profile": profile, "form": form, "documents": documents, "same_number": others,
        "decisions": profile.decisions.select_related("decided_by"),
    })


@admin_only
def document(request, pk):
    found = get_object_or_404(DoctorDocument.objects.select_related("doctor"), pk=pk)
    record("doctor_document_open", request, resource=found)
    # A document from outside is downloaded, not shown inside the console.
    ending = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
    return FileResponse(found.file.open(), content_type=found.content_type, as_attachment=True,
                        filename=f"document-{found.pk}.{ending[found.content_type]}")


# ---- Accounts ----


@admin_only
def account_list(request):
    found, search, role = User.objects.order_by("-pk"), request.GET.get("search", "").strip(), request.GET.get("role", "")
    if role in User.Role.values:
        found = found.filter(role=role)
    if search:
        match = Q(name__icontains=search) | Q(contact__icontains=search)
        found = found.filter(match | Q(pk=int(search)) if search.isdecimal() and len(search) < 12 else match)
        record("account_search", request)
    return render(request, "console/accounts.html", {
        "active": "accounts", "rows": page(request, found), "search": search, "role": role, "roles": User.Role.values,
    })


@admin_only
def account(request, pk):
    user = get_object_or_404(User, pk=pk)
    form, do = submitted(forms.ReasonForm, request), request.POST.get("do")
    if request.method == "POST" and form.is_valid():
        reason, worked = form.cleaned_data["reason"], False
        if do == "suspend":
            worked = tried(request, accounts.suspend, user, request.user, reason, request, form=form,
                           success=_("The account is suspended and signed out everywhere."))
        elif do == "reactivate":
            worked = tried(request, accounts.reactivate, user, request.user, reason, request, form=form,
                           success=_("The account is active again."))
        elif do == "sessions":
            accounts.end_all_sessions(user)
            accounts.log_event(user, "signed_out_by_admin", request.user, reason)
            record("sessions_end", request, resource=user)
            worked = True
        elif do == "mfa" and user.mfa_enabled:
            accounts.turn_off_mfa(user, None, request, by=request.user)
            accounts.log_event(user, "mfa_reset_reason", request.user, reason)
            messages.success(request, _("Two-step sign-in is reset. The person sets it up again when they sign in."))
            worked = True
        if user.pk == request.user.pk:
            update_session_auth_hash(request, user)
        if worked:
            return redirect("console:account", pk)
        user.refresh_from_db()
    if request.method == "GET":
        record("account_open", request, resource=user)
    return render(request, "console/account.html", {
        "active": "accounts", "account": user, "form": form, "events": user.events.select_related("by"),
        "phones": user.api_sessions.filter(revoked_at=None).count(),
    })


# ---- Audit and events ----

AUDIT_HEADER = ["time", "account", "role", "action", "outcome", "record_type", "record", "patient", "address", "detail"]


def find_audit(form):
    entries = AuditLog.objects.all()
    if form.is_valid():
        d = form.cleaned_data
        names = {"account": "actor", "patient": "patient", "action": "action__icontains", "outcome": "outcome",
                 "since": "at__date__gte", "until": "at__date__lte"}
        entries = entries.filter(**{names[k]: v for k, v in d.items() if v})
    return entries


@admin_only
def audit(request):
    form = forms.AuditForm(request.GET)
    entries = find_audit(form)
    if "export" in request.GET:
        record("audit_export", request)
        rows = ([timezone.localtime(e.at).isoformat(timespec="seconds"), e.actor_id, e.actor_role, e.action, e.outcome,
                 e.resource_type, e.resource_id, e.patient_id, e.ip, json.dumps(e.detail) if e.detail else ""]
                for e in entries.iterator())
        return csv_response(AUDIT_HEADER, rows, "audit-log")
    record("audit_open", request)
    return render(request, "console/audit.html", {
        "active": "audit", "form": form, "rows": page(request, entries.select_related("actor"), 100)})


@staff
def events(request):
    return render(request, "console/events.html", {
        "active": "events", "rows": page(request, SystemEvent.objects.all(), 100)})


# ---- Photo reading ----


@staff
def reading(request):
    return render(request, "console/reading.html", {
        "active": "reading", "stats": data.reading_stats(), "profiles": ExtractionProfile.objects.filter(active=True)})


@admin_only
def profile(request, pk):
    """Saving makes a new version and retires this one. Earlier results keep naming the version they used."""
    old = get_object_or_404(ExtractionProfile, pk=pk)
    form = submitted(forms.ProfileForm, request, initial={
        "cycler_model": old.cycler_model, "min_confidence": old.min_confidence,
        "layout": json.dumps(old.layout, indent=2, ensure_ascii=False),
    })
    if request.method == "POST" and form.is_valid():
        same_name = ExtractionProfile.objects.filter(name=old.name)
        new = ExtractionProfile.objects.create(
            name=old.name, version=same_name.first().version + 1, category=old.category, **form.cleaned_data)
        same_name.exclude(pk=new.pk).update(active=False)
        record("reading_profile_change", request, resource=new)
        messages.success(request, _("Saved as version %s.") % new.version)
        return redirect("console:reading")
    return render(request, "console/profile.html", {"active": "reading", "profile": old, "form": form})


# ---- Settings ----


@admin_only
def settings_page(request):
    fixed = [
        (_("Youngest age for patients"), settings.MINIMUM_PATIENT_AGE, "MINIMUM_PATIENT_AGE"),
        (_("Doctors must use two-step sign-in"), _("Yes") if settings.DOCTOR_MFA_REQUIRED else _("No"), "DOCTOR_MFA_REQUIRED"),
        (_("Review target in working days"), settings.REVIEW_TARGET_WORKING_DAYS, "REVIEW_TARGET_WORKING_DAYS"),
        (_("Urgent phone number shown to patients"), settings.URGENT_CONTACT or "–", "URGENT_CONTACT"),
    ]
    policies = [(p, forms.RetentionForm(initial={"days": p.days}, prefix=p.data))
                for p in RetentionPolicy.objects.order_by("data")]
    return render(request, "console/settings.html", {
        "active": "settings", "fields": FieldDefinition.objects.all(), "policies": policies, "fixed": fixed})


@admin_only
@require_POST
def retention(request, pk):
    policy = get_object_or_404(RetentionPolicy, pk=pk)
    form = forms.RetentionForm(request.POST, prefix=policy.data)
    if form.is_valid():
        record("retention_change", request, resource=policy, old=policy.days, new=form.cleaned_data["days"])
        policy.days = form.cleaned_data["days"]
        policy.save()
        messages.success(request, _("Saved."))
    else:
        messages.error(request, _("Enter a number of days from 30 to 36500, or leave it empty."))
    return redirect("console:settings")


@admin_only
def field(request, pk):
    found = get_object_or_404(FieldDefinition, pk=pk)
    form = submitted(forms.FieldForm, request, instance=found)
    if request.method == "POST" and form.is_valid():
        changed = {name: str(form.cleaned_data[name]) for name in form.changed_data}
        form.save()
        record("field_change", request, resource=found, **changed)
        messages.success(request, _("Saved."))
        return redirect("console:settings")
    return render(request, "web/form.html", {
        "form": form, "title": f"{found.label_en} ({found.key})", "button": _("Save"), "active": "settings",
        "intro": _("Limits only ask the patient to look again. They never stop a reading from being sent and are not "
                   "shown as a normal range. A clinician should set them."),
    })
