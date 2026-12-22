"""Signing in and account settings on the web, for doctors, administrators and operators."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from audit.log import record
from config.errors import Problem
from config.web import limited, submitted, tried

from . import forms, services

BACKEND = "accounts.auth.ContactBackend"


def home(request):
    if not request.user.is_authenticated:
        return redirect("sign-in")
    if request.user.is_staff_role:
        return redirect("console:overview")
    if request.user.role == "doctor":
        return redirect("doctor:patients" if request.user.doctor.verification == "verified" else "doctor:verification")
    return render(request, "web/use_the_app.html")


def _signed_in(request, user):
    login(request, user, backend=BACKEND)
    target = request.POST.get("next", "")
    safe = url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    response = redirect(target if safe else "home")
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, user.language, max_age=365 * 86400, samesite="Lax",
                        secure=not settings.DEBUG)
    return response


@limited
def sign_in(request):
    """The second step repeats the password check, so nothing is remembered between the steps."""
    form = submitted(forms.SignInForm, request)
    otp_form, target = None, request.POST.get("next") or request.GET.get("next", "")
    if request.method == "POST" and form.is_valid():
        try:
            user = services.sign_in(**form.cleaned_data, otp=request.POST.get("otp", ""), request=request)
            return _signed_in(request, user)
        except Problem as problem:
            code = problem.get_codes()
            if code == "contact_not_verified":
                return redirect("verify")
            if code in ("otp_required", "wrong_otp"):
                otp_form = forms.OtpForm()
                if code == "wrong_otp":
                    messages.error(request, str(problem.detail))
                form.fields["password"].widget.render_value = True
            else:
                form.add_error(None, str(problem.detail))
    return render(request, "web/sign_in.html", {"form": form, "otp_form": otp_form, "next": target})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("sign-in")


@limited
def register(request):
    form = submitted(forms.RegisterForm, request)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        doctor = {k: data[k] for k in ("legal_name", "registration_number", "specialty", "organizations")}
        if tried(request, services.register, "doctor", data["contact"], data["password"], data["legal_name"],
                 language=translation.get_language(), outside_messages=data["outside_messages"], doctor=doctor, form=form):
            messages.success(request, _("We sent you a code."))
            return redirect("verify")
    return render(request, "web/form.html", {
        "form": form, "title": _("Register as a doctor"), "button": _("Register"),
        "intro": _("After you confirm your contact address you send your license. An administrator checks it before "
                   "you can ask for access to any patient."),
    })


@limited
def verify(request):
    if request.POST.get("do") == "resend":
        form = forms.ContactForm(request.POST)
        if form.is_valid():
            services.resend_code(form.cleaned_data["contact"])
            messages.success(request, _("If this account is waiting for a code, we sent a new one."))
        return redirect("verify")
    form = submitted(forms.VerifyForm, request)
    if request.method == "POST" and form.is_valid():
        try:
            return _signed_in(request, services.verify_contact(**form.cleaned_data))
        except Problem as problem:
            form.add_error(None, str(problem.detail))
    return render(request, "web/verify.html", {"form": form, "resend": forms.ContactForm(prefix=None)})


@limited
def forgot(request):
    form = submitted(forms.ContactForm, request)
    if request.method == "POST" and form.is_valid():
        services.request_password_reset(form.cleaned_data["contact"])
        messages.success(request, _("If this address has an account, we sent it a code."))
        return redirect("reset")
    return render(request, "web/form.html", {"form": form, "title": _("Forgot your password"), "button": _("Send a code")})


@limited
def reset(request):
    form = submitted(forms.ResetForm, request)
    if request.method == "POST" and form.is_valid():
        if tried(request, services.reset_password, form=form, request=request, **form.cleaned_data):
            messages.success(request, _("Your password is changed. Sign in."))
            return redirect("sign-in")
    return render(request, "web/form.html", {"form": form, "title": _("Choose a new password"), "button": _("Save")})


@login_required
def account(request):
    user = request.user
    preferences = submitted(forms.PreferencesForm, request, "preferences",
                            initial={"language": user.language, "outside_messages": user.outside_messages})
    password = submitted(forms.PasswordForm, request, "password")
    contact = submitted(forms.NewContactForm, request, "contact")
    code = submitted(forms.CodeForm, request, "code")
    mfa_off = submitted(forms.ConfirmPasswordForm, request, "mfa_off")
    close = submitted(forms.ConfirmPasswordForm, request, "close")
    do = request.POST.get("do")
    done = False
    if do == "preferences" and preferences.is_valid():
        for field, value in preferences.cleaned_data.items():
            setattr(user, field, value)
        user.save(update_fields=list(preferences.cleaned_data))
        response = redirect("account")
        response.set_cookie(settings.LANGUAGE_COOKIE_NAME, user.language, max_age=365 * 86400, samesite="Lax",
                            secure=not settings.DEBUG)
        return response
    if do == "password" and password.is_valid():
        done = tried(request, services.change_password, user, **password.cleaned_data, request=request, form=password,
                     success=_("Your password is changed. Other devices are signed out."))
    elif do == "contact" and contact.is_valid():
        done = tried(request, services.request_contact_change, user, contact.cleaned_data["password"],
                     contact.cleaned_data["contact"], form=contact, success=_("We sent a code to the new address."))
    elif do == "code" and code.is_valid():
        done = tried(request, services.confirm_contact_change, user, code.cleaned_data["code"], request, form=code,
                     success=_("Your contact address is changed."))
    elif do == "mfa_off" and mfa_off.is_valid():
        done = tried(request, services.turn_off_mfa, user, mfa_off.cleaned_data["password"], request, form=mfa_off,
                     success=_("Two-step sign-in is off."))
    elif do == "sessions":
        services.end_all_sessions(user)
        record("sessions_end", request)
        messages.success(request, _("All other devices are signed out."))
        done = True
    elif do == "close" and not user.is_staff_role and close.is_valid():
        if tried(request, services.close_account, user, close.cleaned_data["password"], request, form=close):
            logout(request)
            return redirect("sign-in")
    if done:
        update_session_auth_hash(request, user)
        return redirect("account")
    return render(request, "web/account.html", {
        "preferences": preferences, "password": password, "contact": contact, "code": code, "mfa_off": mfa_off,
        "close": close, "phones": user.api_sessions.filter(revoked_at=None).order_by("-refreshed_at"),
        "mfa_required": services.mfa_required(user),
    })


@login_required
def mfa(request):
    """Set up two-step sign-in. The recovery codes are shown once."""
    if request.user.mfa_enabled:
        return redirect("account")
    form = submitted(forms.CodeForm, request)
    if request.method == "POST" and form.is_valid():
        try:
            codes = services.confirm_mfa(request.user, form.cleaned_data["code"], request)
            return render(request, "web/recovery_codes.html", {"codes": codes})
        except Problem as problem:
            form.add_error(None, str(problem.detail))
    # The page shows the same secret after a wrong code, so the person need not scan again.
    setup = services.mfa_setup(request.user) if request.method == "POST" and request.user.mfa_secret \
        else services.start_mfa(request.user)
    return render(request, "web/mfa.html", {"form": form, "setup": setup,
                                            "required": services.mfa_required(request.user)})
