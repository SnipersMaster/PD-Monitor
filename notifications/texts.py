"""The words of every message, in both languages. None may hold health information or a patient's name,
because these texts pass through outside companies and show on locked screens."""

from django.utils import translation
from django.utils.translation import gettext

_ = str  # marks texts for translation; they are translated when sent (see makemessages in docs/operations.md)

TEXTS = {
    "code": _("Your PD Monitor code is %(code)s. It works for 15 minutes. Do not share it."),
    "already_registered": _("Someone tried to register with this address, which already has a PD Monitor account. "
                            "If it was you, sign in or reset your password."),
    "contact_changed": _("The contact address of your PD Monitor account was changed. "
                         "If this was not you, contact the platform administrator."),
    "question_reminder": _("You have an unread message in PD Monitor. Open the app to see it."),
    "verification_decided": _("There is an answer about your doctor verification."),
    "access_requested": _("Someone asks for access to your record. Open the app to decide."),
    "access_approved": _("A patient approved your request."),
    "access_declined": _("A patient declined your request."),
    "access_ended": _("Access to a patient record has ended."),
    "ready_to_check": _("Your photos have been read. Check the values and send them."),
    "submission_sent": _("A patient sent new readings."),
    "question_asked": _("Your doctor has a question for you."),
    "question_answered": _("A patient answered your question."),
    "submission_reviewed": _("Your doctor has reviewed your readings."),
}


def text_for(kind, language, **values):
    with translation.override(language):
        text = gettext(TEXTS[kind])
    return text % values if values else text
