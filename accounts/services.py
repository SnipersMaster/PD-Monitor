"""Everything that changes an account. The API and the web pages both call these."""

import io
import secrets

import pyotp
import segno
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.translation import gettext as _

from audit.log import record, system_event
from config.errors import Conflict, Problem

from .models import AccountEvent, ApiSession, DoctorProfile, OneTimeCode, RecoveryCode, User, keyed_hash

FAILURES_ALLOWED = 10
FAILURE_WINDOW = 15 * 60
CODES_PER_HOUR = 5


def log_event(user, event, by=None, reason=""):
    AccountEvent.objects.create(user=user, event=event, by=by, reason=reason)


def check_new_password(password, user=None):
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise Problem("weak_password", " ".join(error.messages))


# ---- Codes sent to a contact address ----


def count_up(key, seconds):
    cache.add(key, 0, seconds)
    try:
        return cache.incr(key)
    except ValueError:  # it expired in between
        cache.set(key, 1, seconds)
        return 1


def send_code(user, purpose, new_contact=""):
    """Replace any earlier code for this purpose and send a new one, a few times an hour at most."""
    from notifications.send import send_account_message

    address = new_contact or user.contact
    if count_up(f"codes:{keyed_hash(address)}", 3600) > CODES_PER_HOUR:
        return
    user.codes.filter(purpose=purpose, used_at=None).delete()
    code = f"{secrets.randbelow(10**6):06d}"
    user.codes.create(
        purpose=purpose,
        code_hash=keyed_hash(f"{user.pk}:{code}"),
        new_contact=new_contact,
        expires_at=timezone.now() + settings.CONTACT_CODE_LIFE,
    )
    send_account_message(address, "code", user.language, code=code)


def use_code(user, purpose, code):
    """Return the code's record when it is right, otherwise refuse. A wrong try is counted for good."""
    entry = user.codes.filter(purpose=purpose, used_at=None, expires_at__gt=timezone.now()).order_by("-id").first()
    if entry and entry.attempts < OneTimeCode.MAX_ATTEMPTS:
        # Counted before it is checked, in one statement, so parallel guesses do not get extra tries.
        counted = OneTimeCode.objects.filter(
            pk=entry.pk, used_at=None, attempts__lt=OneTimeCode.MAX_ATTEMPTS
        ).update(attempts=F("attempts") + 1)
        if counted and constant_time_compare(entry.code_hash, keyed_hash(f"{user.pk}:{str(code).strip()}")):
            if OneTimeCode.objects.filter(pk=entry.pk, used_at=None).update(used_at=timezone.now()):
                return entry
    raise Problem("wrong_code", _("That code is wrong or too old. Ask for a new one."))


# ---- Registration ----


@transaction.atomic
def register(role, contact, password, name, language="en", outside_messages=False, doctor=None, patient=None):
    """Start an account and send a code to its contact address.

    The answer is the same when the address already has an account, so nobody can use
    this to find out who is registered. The owner of that account gets a message instead.
    """
    from care.models import Patient
    from notifications.send import send_account_message

    check_new_password(password)
    existing = User.objects.select_for_update().exclude(status=User.Status.CLOSED).filter(contact=contact).first()
    if existing and existing.status != User.Status.PENDING:
        send_account_message(contact, "already_registered", existing.language)
        return
    user = existing or User(contact=contact)
    if existing:  # an unconfirmed start-over: its details are replaced
        DoctorProfile.objects.filter(user=user).delete()
        Patient.objects.filter(user=user).delete()
    user.role, user.name, user.language, user.outside_messages = role, name, language, outside_messages
    user.set_password(password)
    user.save()
    if role == User.Role.DOCTOR:
        DoctorProfile.objects.create(user=user, **doctor)
    elif role == User.Role.PATIENT:
        Patient.objects.create(user=user, name=name, **patient)
    log_event(user, "registered")
    send_code(user, OneTimeCode.Purpose.CONTACT)


def open_account(contact):
    return User.objects.exclude(status=User.Status.CLOSED).filter(contact=contact).first()


def verify_contact(contact, password, code):
    """Confirm the address. The password is needed too: the code alone would open an account
    that somebody else had started with this address and their own password."""
    user = check_credentials(contact, password)
    if user.status != User.Status.PENDING:
        raise Conflict("already_verified", _("This account is already confirmed. Sign in."))
    use_code(user, OneTimeCode.Purpose.CONTACT, code)
    user.status, user.contact_verified_at = User.Status.ACTIVE, timezone.now()
    user.save(update_fields=["status", "contact_verified_at"])
    log_event(user, "contact_verified")
    return user


def resend_code(contact):
    user = open_account(contact)
    if user and user.status == User.Status.PENDING:
        send_code(user, OneTimeCode.Purpose.CONTACT)


# ---- Signing in ----

_NO_USER_HASH = None


def check_credentials(contact, password, request=None):
    """The account for this contact and password. Says the same thing whichever of them is wrong."""
    global _NO_USER_HASH
    key = f"failures:{keyed_hash(contact)}"
    if cache.get(key, 0) >= FAILURES_ALLOWED:
        raise Problem("too_many_tries", _("Too many tries. Wait 15 minutes, or reset your password."), 429)
    user = open_account(contact)
    if user is None:
        # Same work as a real check, so the time taken does not show that there is no account.
        _NO_USER_HASH = _NO_USER_HASH or make_password("unused")
        check_password(password, _NO_USER_HASH)
    if user is None or not user.check_password(password):
        count_failure(key, request, user)
        raise Problem("wrong_login", _("Wrong contact or password."), 401)
    return user


def count_failure(key, request, user):
    record("sign_in", request, actor=user, outcome="failed")
    if count_up(key, FAILURE_WINDOW) == FAILURES_ALLOWED:
        system_event("many_failed_sign_ins", "An account was locked for 15 minutes after repeated failed sign-ins.",
                     "warning", account=user.pk if user else None)


def sign_in(contact, password, otp="", request=None):
    """Check everything needed to sign in and return the account."""
    user = check_credentials(contact, password, request)
    if user.status == User.Status.PENDING:
        raise Problem("contact_not_verified", _("Confirm your contact address first."), 403)
    if user.status == User.Status.SUSPENDED:
        record("sign_in", request, actor=user, outcome="denied")
        raise Problem("suspended", _("This account is suspended. Contact the platform administrator."), 403)
    if user.mfa_enabled:
        if not otp:
            raise Problem("otp_required", _("Enter the code from your authenticator app."), 401)
        key = f"failures:{keyed_hash(contact)}"
        if not check_second_step(user, otp):
            count_failure(key, request, user)
            raise Problem("wrong_otp", _("That code is wrong or already used."), 401)
    cache.delete(f"failures:{keyed_hash(contact)}")
    record("sign_in", request, actor=user)
    return user


def start_api_session(user, device=""):
    session = ApiSession(user=user, device=device[:80])
    return session, session.issue()


def refresh_api_session(token):
    hashed, now = ApiSession.hash(token), timezone.now()
    with transaction.atomic():
        session = ApiSession.objects.select_for_update(of=("self",)).select_related("user").filter(refresh_hash=hashed).first()
        if session and session.revoked_at is None and session.refresh_expires_at > now and session.user.is_active:
            return session.issue()
    # A token that was already exchanged means that two parties hold it, so the session ends.
    if ApiSession.objects.filter(previous_refresh_hash=hashed, revoked_at=None).update(revoked_at=now):
        system_event("reused_token", "A phone session was ended because an old token was used again.", "warning")
    raise Problem("signed_out", _("Sign in again."), 401)


def end_all_sessions(user):
    user.api_sessions.filter(revoked_at=None).update(revoked_at=timezone.now())
    user.session_epoch += 1
    user.save(update_fields=["session_epoch"])


# ---- Passwords and contact changes ----


def request_password_reset(contact):
    user = open_account(contact)
    if user and user.status in (User.Status.ACTIVE, User.Status.PENDING):
        send_code(user, OneTimeCode.Purpose.PASSWORD)


def reset_password(contact, code, password, request=None):
    user = open_account(contact)
    if user is None:
        raise Problem("wrong_code", _("That code is wrong or too old. Ask for a new one."))
    check_new_password(password, user)
    use_code(user, OneTimeCode.Purpose.PASSWORD, code)
    user.set_password(password)
    if user.status == User.Status.PENDING:  # the code also proves the address
        user.status, user.contact_verified_at = User.Status.ACTIVE, timezone.now()
    user.save()
    end_all_sessions(user)
    cache.delete(f"failures:{keyed_hash(contact)}")
    log_event(user, "password_reset", by=user)
    record("password_reset", request, actor=user)


def change_password(user, old, new, request=None):
    if not user.check_password(old):
        raise Problem("wrong_password", _("Your current password is wrong."))
    check_new_password(new, user)
    user.set_password(new)
    user.save(update_fields=["password"])
    end_all_sessions(user)
    log_event(user, "password_changed", by=user)
    record("password_change", request, actor=user)


def request_contact_change(user, password, contact):
    if not user.check_password(password):
        raise Problem("wrong_password", _("Your current password is wrong."))
    if open_account(contact) is None:
        send_code(user, OneTimeCode.Purpose.NEW_CONTACT, new_contact=contact)


def confirm_contact_change(user, code, request=None):
    # Not one transaction: a wrong code raises, and the count of tries must survive that.
    entry = use_code(user, OneTimeCode.Purpose.NEW_CONTACT, code)
    if open_account(entry.new_contact):
        raise Problem("wrong_code", _("That code is wrong or too old. Ask for a new one."))
    from notifications.send import send_account_message

    send_account_message(user.contact, "contact_changed", user.language)
    user.contact, user.contact_verified_at = entry.new_contact, timezone.now()
    user.save(update_fields=["contact", "contact_verified_at"])
    log_event(user, "contact_changed", by=user)
    record("contact_change", request, actor=user)


# ---- Two-step sign-in ----


def start_mfa(user):
    """A secret for the authenticator app. It counts only after confirm_mfa."""
    if user.mfa_enabled:
        raise Conflict("mfa_on", _("Two-step sign-in is already on."))
    secret = pyotp.random_base32()
    user.set_mfa_secret(secret)
    user.save(update_fields=["mfa_secret"])
    return mfa_setup(user)


def mfa_setup(user):
    secret = user.get_mfa_secret()
    uri = pyotp.TOTP(secret).provisioning_uri(user.contact, issuer_name="PD Monitor")
    return {"secret": secret, "uri": uri, "qr_svg": qr_svg(uri)}


def qr_svg(text):
    out = io.BytesIO()
    segno.make(text, error="m").save(out, kind="svg", scale=6, border=4, light="#fff", xmldecl=False)
    return out.getvalue().decode()


def check_totp(user, code):
    totp, now = pyotp.TOTP(user.get_mfa_secret()), int(timezone.now().timestamp()) // 30
    for step in (now - 1, now, now + 1):
        if constant_time_compare(totp.generate_otp(step), str(code).strip()):
            # Each code works once, even inside its 30 seconds.
            return bool(User.objects.filter(pk=user.pk, mfa_last_step__lt=step).update(mfa_last_step=step))
    return False


def check_second_step(user, code):
    if check_totp(user, code):
        return True
    hashed = keyed_hash(f"{user.pk}:{str(code).strip().lower()}")
    return bool(user.recovery_codes.filter(code_hash=hashed, used_at=None).update(used_at=timezone.now()))


@transaction.atomic
def confirm_mfa(user, code, request=None):
    """Turn two-step sign-in on and return the recovery codes, which are shown only this once."""
    if user.mfa_enabled or not user.mfa_secret or not check_totp(user, code):
        raise Problem("wrong_otp", _("That code is wrong or already used."))
    user.mfa_enabled = True
    user.save(update_fields=["mfa_enabled"])
    codes = [secrets.token_hex(5) for _i in range(8)]
    user.recovery_codes.all().delete()
    RecoveryCode.objects.bulk_create(RecoveryCode(user=user, code_hash=keyed_hash(f"{user.pk}:{c}")) for c in codes)
    log_event(user, "mfa_on", by=user)
    record("mfa_on", request, actor=user)
    return codes


def mfa_required(user):
    return user.is_staff_role or (user.role == User.Role.DOCTOR and settings.DOCTOR_MFA_REQUIRED)


def turn_off_mfa(user, password, request=None, by=None):
    """By the person with their password, or by an administrator (`by`) after an identity check."""
    if by is None:
        if not user.check_password(password):
            raise Problem("wrong_password", _("Your current password is wrong."))
        if mfa_required(user):
            raise Problem("mfa_required", _("Two-step sign-in is required for this account."), 403)
    user.mfa_enabled, user.mfa_secret = False, ""
    user.save(update_fields=["mfa_enabled", "mfa_secret"])
    user.recovery_codes.all().delete()
    if by:
        end_all_sessions(user)
    log_event(user, "mfa_off", by=by or user)
    record("mfa_off", request, actor=by or user, resource=user)


# ---- Suspending, reactivating and closing ----


@transaction.atomic
def suspend(user, by, reason, request=None):
    if user.pk == by.pk:
        raise Problem("own_account", _("You cannot suspend your own account."))
    if user.status != User.Status.ACTIVE:
        raise Conflict("wrong_status", _("Only an active account can be suspended."))
    user.status = User.Status.SUSPENDED
    user.save(update_fields=["status"])
    end_all_sessions(user)
    log_event(user, "suspended", by, reason)
    record("account_suspend", request, actor=by, resource=user)


@transaction.atomic
def reactivate(user, by, reason, request=None):
    if user.status != User.Status.SUSPENDED:
        raise Conflict("wrong_status", _("Only a suspended account can be reactivated."))
    user.status = User.Status.ACTIVE
    user.save(update_fields=["status"])
    log_event(user, "reactivated", by, reason)
    record("account_reactivate", request, actor=by, resource=user)


@transaction.atomic
def close_account(user, password, request=None):
    """End the account. Health records stay until their retention period ends, but nobody can open them."""
    from care.services import end_all_relationships

    if not user.check_password(password):
        raise Problem("wrong_password", _("Your current password is wrong."))
    end_all_relationships(user, request)
    record("account_close", request, actor=user, resource=user)
    user.status = User.Status.CLOSED
    user.set_unusable_password()
    user.save(update_fields=["status", "password"])
    user.device_tokens.all().delete()
    end_all_sessions(user)
    log_event(user, "closed", by=user)


# ---- Doctors ----


@transaction.atomic
def update_doctor(profile, changes, request=None):
    changed = [field for field, value in changes.items() if getattr(profile, field) != value]
    if not changed:
        return
    for field in changed:
        setattr(profile, field, changes[field])
    if profile.verification == DoctorProfile.Verification.VERIFIED:
        profile.changed_since_verified = True
    profile.save()
    log_event(profile.user, "professional_details_changed", by=profile.user, reason=", ".join(changed))
    record("doctor_details_change", request, resource=profile, fields=changed)


def add_document(profile, kind, upload, request=None):
    from .files import check_document

    content_type = check_document(upload)
    document = profile.documents.create(kind=kind, file=upload, content_type=content_type)
    V = DoctorProfile.Verification
    if profile.verification in (V.INCOMPLETE, V.MORE_INFO, V.REJECTED):
        profile.verification = V.PENDING
        profile.save(update_fields=["verification"])
        log_event(profile.user, "verification_requested", by=profile.user)
    record("doctor_document_upload", request, resource=document)
    return document


@transaction.atomic
def decide_doctor(profile, by, decision, reason, source="", license_expires_on=None, request=None):
    from notifications.send import notify

    V = DoctorProfile.Verification
    if decision not in (V.VERIFIED, V.REJECTED, V.MORE_INFO):
        raise ValueError(decision)
    if profile.verification == V.INCOMPLETE:
        raise Conflict("no_documents", _("This doctor has not sent any documents yet."))
    if decision == V.VERIFIED and (not source or not license_expires_on or license_expires_on < timezone.localdate()):
        raise Problem("missing_check", _("Enter the register you checked and a license expiry date that has not passed."))
    profile.decisions.create(
        decision=decision, reason=reason, source=source, license_expires_on=license_expires_on, decided_by=by
    )
    profile.verification = decision
    if decision == V.VERIFIED:
        profile.license_expires_on = license_expires_on
    profile.changed_since_verified = False
    profile.save()
    log_event(profile.user, f"doctor_{decision}", by, reason)
    record("doctor_decision", request, actor=by, resource=profile, decision=decision)
    notify(profile.user, "verification_decided")
