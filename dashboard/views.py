"""The doctor's web pages. Each one asks care.policy what this doctor may see, as the API does."""

from collections import defaultdict
from datetime import date

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from accounts import services as accounts
from accounts.forms import DoctorDetailsForm, DocumentForm
from accounts.services import count_up
from audit.log import record
from care import services as care
from care.models import Relationship
from care.policy import doctor_block, get_allowed, patients_of, submissions_of
from config.web import role_required, submitted, tried
from notifications.texts import text_for
from records import services as records
from records.models import ClinicalNote, FieldDefinition, Submission
from records.views import send_photo
from reports import data
from reports.charts import trend_charts
from reports.views import export_patient

from . import forms

doctor_only = role_required("doctor")


def page(request, rows, size=50):
    return Paginator(rows, size).get_page(request.GET.get("page"))


def open_patient(request, pk, action):
    patient = get_allowed(patients_of(request.user), request, action, "patient", pk=pk)
    record(action, request, resource=patient, patient=patient)
    return patient


@doctor_only
def patients(request):
    found, search = patients_of(request.user), request.GET.get("search", "").strip()
    if search:
        found = found.filter(name__icontains=search)
    rows = page(request, data.patient_rows(found))
    links = {link.patient_id: link for link in request.user.relationships.filter(status="active")}
    for patient in rows:
        patient.link = links[patient.pk]
    record("patient_list", request)
    waiting = request.user.relationships.filter(status="pending", expires_at__gt=timezone.now())
    return render(request, "dashboard/patients.html", {
        "active": "patients", "rows": rows, "search": search, "waiting": waiting, "blocked": doctor_block(request.user),
    })


@doctor_only
def ask_access(request):
    form = submitted(forms.CodeForm, request, organizations=request.user.doctor.organizations)
    if request.method == "POST" and form.is_valid():
        # Codes are long, but guessing them is still limited.
        if count_up(f"invitation:{request.user.pk}", 3600) > 20:
            form.add_error(None, _("Too many tries. Wait an hour."))
        elif tried(request, care.use_invitation, request.user, **form.cleaned_data, request=request, form=form,
                   success=_("The patient has been asked. You see the record once they approve.")):
            return redirect("doctor:patients")
    return render(request, "web/form.html", {
        "form": form, "title": _("Ask for access to a patient"), "button": _("Ask for access"), "active": "patients",
        "intro": _("The patient makes a code in the app and gives it to you. It works once, for three days."),
    })


@doctor_only
@require_POST
def leave(request, pk):
    tried(request, care.leave, request.user, pk, request, success=_("Your access has ended."))
    return redirect("doctor:patients")


@doctor_only
def patient(request, pk):
    p = open_patient(request, pk, "patient_open")
    kind, status = request.GET.get("kind", ""), request.GET.get("status", "")
    sent = p.submissions.select_related("sent_by")
    if kind in FieldDefinition.Kind.values:
        sent = sent.filter(kind=kind)
    if status in Submission.Status.values:
        sent = sent.filter(status=status)
    note_form = submitted(forms.NoteForm, request, "note")
    plan_form = submitted(forms.PlanForm, request, "plan", initial={"treatment_type": p.treatment_type})
    do = request.POST.get("do")
    if do == "note" and note_form.is_valid():
        records.add_note(p, request.user, note_form.cleaned_data["text"], shared=note_form.cleaned_data["shared"],
                         request=request)
        return redirect("doctor:patient", pk)
    if do == "plan" and plan_form.is_valid():
        records.add_plan(p, request.user, request, **plan_form.cleaned_data)
        return redirect("doctor:patient", pk)
    plans = list(p.plans.select_related("author__doctor"))
    today = timezone.localdate()
    age = today.year - p.birth_date.year - ((today.month, today.day) < (p.birth_date.month, p.birth_date.day))
    return render(request, "dashboard/patient.html", {
        "patient": p, "age": age, "active": "patients", "tab": "record",
        "rows": page(request, sent, 30), "kind": kind, "status": status,
        "kinds": FieldDefinition.Kind.choices,
        "statuses": ["submitted", "clarification", "reviewed", "awaiting_confirmation"],
        "notes": records.visible_notes(request.user, p),
        "note_form": note_form, "plan_form": plan_form, "plans": plans, "changes": p.changes.all()[:20],
        "link": Relationship.objects.get(patient=p, member=request.user, status="active"),
    })


@doctor_only
@require_POST
def amend_note(request, pk):
    notes = ClinicalNote.objects.filter(patient__in=patients_of(request.user))
    note = get_allowed(notes, request, "note_amend", "note", pk=pk)
    form = forms.NoteForm(request.POST)
    if form.is_valid():
        tried(request, records.amend_note, note, request.user, form.cleaned_data["text"], form.cleaned_data["shared"],
              request, success=_("The note is changed. The earlier text is kept."))
    else:
        messages.error(request, _("The note was not changed: it needs some text."))
    if note.submission_id:
        return redirect("doctor:submission", note.submission_id)
    return redirect("doctor:patient", note.patient_id)


@doctor_only
def trends(request, pk=None):
    if pk is None:
        rows = patients_of(request.user).order_by("name")
        return render(request, "dashboard/choose_patient.html", {"rows": rows, "active": "trends"})
    p = open_patient(request, pk, "trends_open")
    form = forms.PeriodForm(request.GET)
    since, until = form.dates()
    unconfirmed = p.submissions.filter(status__in=Submission.DRAFT)
    return render(request, "dashboard/trends.html", {
        "patient": p, "active": "trends", "tab": "trends", "form": form, "since": since, "until": until,
        "charts": trend_charts(data.trends(p, since, until)), "unconfirmed": unconfirmed.count(),
    })


@doctor_only
def export(request, pk):
    form = forms.PeriodForm({"period": "own", "since": request.GET.get("since"), "until": request.GET.get("until")})
    return export_patient(request, pk, *form.dates())


@doctor_only
def review_list(request):
    sent = submissions_of(request.user).select_related("patient", "sent_by").order_by("-confirmed_at")
    waiting = page(request, sent.filter(status="submitted"))
    now = timezone.now()
    for submission in waiting:
        submission.late = data.review_due(submission.confirmed_at) < now
    record("submission_list", request)
    return render(request, "dashboard/review.html", {
        "rows": waiting, "questions": sent.filter(status="clarification"), "active": "review",
    })


def tables(observations, language):
    """The main values as a list, and each cycle, exchange or bag as one row of a table."""
    main, parts = [], defaultdict(lambda: ([], defaultdict(dict)))
    for o in observations:
        o.label = o.field.label_ar if language == "ar" else o.field.label_en
        o.shown = o.value
        if o.field.type == "choice":
            o.shown = next((c[2 if language == "ar" else 1] for c in o.field.choices if c[0] == o.value), o.value)
        elif o.field.type == "duration" and o.value:
            o.shown = f"{int(o.value) // 60}:{int(o.value) % 60:02d}"
            o.unit = ""
        elif o.field.type == "date" and o.value:
            o.shown = date_format(date.fromisoformat(o.value), "j M Y")
        if o.field.part == "main":
            main.append(o)
        else:
            columns, rows = parts[o.field.part]
            if o.field.pk not in [c.pk for c in columns]:
                columns.append(o.field)
            rows[o.number][o.field.pk] = o
    out = []
    for part, (columns, rows) in parts.items():
        columns.sort(key=lambda f: f.order)
        for f in columns:
            f.label = f.label_ar if language == "ar" else f.label_en
        out.append({"part": part, "columns": columns,
                    "rows": [(number, [rows[number].get(f.pk) for f in columns]) for number in sorted(rows)]})
    main.sort(key=lambda o: o.field.order)
    return main, out


@doctor_only
def submission(request, pk):
    found = submissions_of(request.user).select_related("patient", "sent_by", "confirmed_by", "reviewed_by__doctor")
    s = get_allowed(found, request, "submission_open", "submission", pk=pk)
    question = submitted(forms.QuestionForm, request, "question")
    note = submitted(forms.NoteForm, request, "note")
    do = request.POST.get("do")
    worked = False
    if do == "review":
        worked = tried(request, records.review, s, request.user, request, success=_("Marked as reviewed."))
    elif do == "question" and question.is_valid():
        worked = tried(request, records.ask, s, request.user, question.cleaned_data["question"], request, form=question,
                       success=_("Your question is sent."))
    elif do == "note" and note.is_valid():
        records.add_note(s.patient, request.user, note.cleaned_data["text"], s, note.cleaned_data["shared"], request)
        worked = True
    if worked:
        return redirect("doctor:submission", pk)
    if request.method == "GET":
        record("submission_open", request, resource=s, patient=s.patient)
    values = list(s.observations.select_related("field", "entered_by", "verified_by").prefetch_related("corrections__by"))
    main, groups = tables(values, request.LANGUAGE_CODE)
    neighbours = s.patient.submissions.filter(confirmed_at__isnull=False).order_by("confirmed_at")
    here = s.confirmed_at
    return render(request, "dashboard/submission.html", {
        "s": s, "patient": s.patient, "active": "review", "main": main, "groups": groups,
        "photos": s.photos.all(), "questions": s.clarifications.select_related("doctor__doctor", "answered_by"),
        "notes": records.visible_notes(request.user, s.patient).filter(submission=s),
        "question_form": question, "note_form": note,
        "corrected": [o for o in values if o.corrections.all()],
        "earlier": here and neighbours.filter(confirmed_at__lt=here).last(),
        "later": here and neighbours.filter(confirmed_at__gt=here).first(),
        "due": here and data.review_due(here),
    })


@doctor_only
def photo(request, pk):
    return send_photo(request, pk)


@doctor_only
def verification(request):
    profile = request.user.doctor
    names = ("legal_name", "registration_number", "specialty")
    initial = {**{n: getattr(profile, n) for n in names}, "organizations": "\n".join(profile.organizations)}
    details = submitted(DoctorDetailsForm, request, "details", initial=initial)
    document = submitted(DocumentForm, request, "document")
    do, worked = request.POST.get("do"), False
    if do == "details" and details.is_valid():
        accounts.update_doctor(profile, details.cleaned_data, request)
        messages.success(request, _("Saved."))
        worked = True
    elif do == "document" and document.is_valid():
        worked = tried(request, accounts.add_document, profile, document.cleaned_data["kind"],
                       document.cleaned_data["file"], request, form=document, success=_("Your document is sent."))
    if worked:
        return redirect("doctor:verification")
    kinds = DocumentForm.KINDS
    return render(request, "dashboard/verification.html", {
        "profile": profile, "details": details, "document": document, "active": "verification",
        "documents": [(kinds[d.kind], d.uploaded_at) for d in profile.documents.all()],
        "last": profile.decisions.first(), "blocked": doctor_block(request.user),
    })


@doctor_only
def notifications(request):
    if request.method == "POST":
        request.user.notifications.filter(read_at=None).update(read_at=timezone.now())
        return redirect("doctor:notifications")
    rows = page(request, request.user.notifications.all())
    for note in rows:
        note.text = text_for(note.kind, request.LANGUAGE_CODE)
    return render(request, "dashboard/notifications.html", {"rows": rows})
