from django import forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from .contacts import clean_contact
from .models import DoctorDocument


class ContactField(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(**{"label": _("Email or mobile number"), "max_length": 254, **kwargs})
        self.widget.attrs.update(autocomplete="username", dir="ltr")

    def clean(self, value):
        return clean_contact(super().clean(value))


class PasswordField(forms.CharField):
    def __init__(self, new=False, **kwargs):
        widget = forms.PasswordInput(attrs={"autocomplete": "new-password" if new else "current-password", "dir": "ltr"})
        if new:
            kwargs.setdefault("help_text", _("At least 10 characters."))
        super().__init__(**{"label": _("Password"), "max_length": 128, "strip": False, "widget": widget, **kwargs})


class CodeField(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(**{"label": _("Code"), "max_length": 20, **kwargs})
        self.widget.attrs.update(autocomplete="one-time-code", dir="ltr")


class SignInForm(forms.Form):
    contact = ContactField()
    password = PasswordField()


class OtpForm(forms.Form):
    otp = CodeField(label=_("Code from your authenticator app"), help_text=_("Or one of your recovery codes."))


class DoctorDetailsForm(forms.Form):
    legal_name = forms.CharField(label=_("Full legal name"), max_length=120)
    registration_number = forms.CharField(label=_("Professional registration number"), max_length=40)
    specialty = forms.CharField(label=_("Specialty"), max_length=80)
    organizations = forms.CharField(
        label=_("Hospitals or clinics"), help_text=_("One on each line, five at most."),
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean_organizations(self):
        names = [line.strip() for line in self.cleaned_data["organizations"].splitlines() if line.strip()]
        if not 1 <= len(names) <= 5 or any(len(name) > 120 for name in names):
            raise forms.ValidationError(_("Enter one to five names."))
        return names


class RegisterForm(DoctorDetailsForm):
    contact = ContactField()
    password = PasswordField(new=True)
    outside_messages = forms.BooleanField(
        label=_("Also send me alerts by SMS, email or push message. These pass through companies that may be "
                "outside Oman, and never hold health information."), required=False,
    )


class VerifyForm(forms.Form):
    contact = ContactField()
    password = PasswordField()
    code = CodeField(label=_("Code we sent you"))


class ContactForm(forms.Form):
    contact = ContactField()


class ResetForm(forms.Form):
    contact = ContactField()
    code = CodeField(label=_("Code we sent you"))
    password = PasswordField(new=True, label=_("New password"))


class PreferencesForm(forms.Form):
    language = forms.ChoiceField(label=_("Language"), choices=settings.LANGUAGES)
    outside_messages = forms.BooleanField(
        label=_("Send me alerts by SMS, email or push message as well"), required=False
    )


class PasswordForm(forms.Form):
    old = PasswordField(label=_("Current password"))
    new = PasswordField(new=True, label=_("New password"))


class NewContactForm(forms.Form):
    contact = ContactField(label=_("New email or mobile number"))
    password = PasswordField(label=_("Current password"))


class CodeForm(forms.Form):
    code = CodeField()


class ConfirmPasswordForm(forms.Form):
    password = PasswordField(label=_("Current password"))


class DocumentForm(forms.Form):
    KINDS = {
        DoctorDocument.Kind.LICENSE: _("License"),
        DoctorDocument.Kind.SPECIALTY: _("Specialty certificate"),
        DoctorDocument.Kind.IDENTITY: _("Identity document"),
        DoctorDocument.Kind.OTHER: _("Other document"),
    }
    kind = forms.ChoiceField(label=_("Kind of document"), choices=list(KINDS.items()))
    file = forms.FileField(label=_("File"), help_text=_("A PDF or a picture."))
