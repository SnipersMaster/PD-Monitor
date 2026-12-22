from django import template
from django.utils.translation import gettext_lazy as _

register = template.Library()

WORDS = {
    # Submission states, as the doctor reads them
    "pending": _("Being put together"), "processing": _("Photos are being read"),
    "awaiting_confirmation": _("Not confirmed by the patient"), "submitted": _("To review"),
    "clarification": _("Question sent"), "reviewed": _("Reviewed"),
    # Kinds
    "apd": _("APD treatment"), "capd": _("CAPD day"), "measurement": _("Measurements"),
    # How a value came to be
    "photo": _("Read from the photo"), "typed": _("Typed in"),
    "unsure": _("Hard to read"), "unreadable": _("Not readable"), "photos_disagree": _("Photos disagree"),
    "confirmed": _("Confirmed"), "corrected": _("Corrected"), "unconfirmed": _("Not confirmed"),
    "patient": _("Patient"), "caregiver": _("Caregiver"), "doctor": _("Doctor"), "admin": _("Administrator"),
    "operator": _("Operator"),
    "cycle": _("Cycle"), "exchange": _("Exchange"), "bag": _("Bag"),
    "apd_machine": _("APD machine"), "capd_log": _("CAPD log"), "bag_label": _("Solution bag label"),
    "blood_pressure": _("Blood pressure device"), "weight": _("Scale"), "temperature": _("Thermometer"),
    "other": _("Other picture"),
    # Doctor verification and accounts
    "incomplete": _("Documents missing"), "more_info": _("More information needed"), "verified": _("Verified"),
    "rejected": _("Rejected"), "active": _("Active"), "suspended": _("Suspended"), "closed": _("Closed"),
    # Profile fields
    "name": _("Name"), "birth_date": _("Birth date"), "treatment_type": _("Treatment"), "cycler_model": _("APD machine model"),
}
TONES = {
    "submitted": "warn", "clarification": "warn", "awaiting_confirmation": "warn", "reviewed": "good",
    "verified": "good", "rejected": "bad", "more_info": "warn", "incomplete": "warn", "active": "good",
    "suspended": "bad", "failed": "bad", "denied": "bad", "error": "bad", "warning": "warn", "ok": "good",
}


@register.filter
def word(value):
    return WORDS.get(value, value)


@register.filter
def verification(value):
    return _("Waiting for an administrator") if value == "pending" else word(value)


@register.filter
def tone(value):
    return TONES.get(value, "")


@register.filter
def named(user):
    """A doctor by legal name, anyone else by account name."""
    if user is None:
        return "–"
    return user.doctor.legal_name if user.role == "doctor" else user.name


@register.filter
def bytes_text(size):
    for unit in ("B", "kB", "MB", "GB"):
        if size < 1000:
            return f"{size:.0f} {unit}"
        size /= 1000
    return f"{size:.1f} TB"


@register.simple_tag(takes_context=True)
def with_query(context, **changes):
    """The address of this page with some query values changed."""
    query = context["request"].GET.copy()
    for key, value in changes.items():
        query[key] = value
    return "?" + query.urlencode()
