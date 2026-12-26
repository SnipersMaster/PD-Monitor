import hashlib
import hmac
import secrets
import uuid

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


def keyed_hash(text):
    """For short codes: without the secret key, a stolen database does not reveal them by guessing."""
    return hmac.new(settings.SECRET_KEY.encode(), str(text).encode(), hashlib.sha256).hexdigest()


def _cipher():
    import base64

    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"mfa:" + settings.SECRET_KEY.encode()).digest()))


def private_path(instance, filename):
    """Files get a random name. The name the person used is never kept."""
    return f"{instance._meta.model_name}/{uuid.uuid4().hex}"


class UserManager(BaseUserManager):
    def get_by_natural_key(self, contact):
        return self.exclude(status=User.Status.CLOSED).get(contact=contact)


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        PATIENT = "patient"
        CAREGIVER = "caregiver"
        DOCTOR = "doctor"
        ADMIN = "admin"  # accounts, verification and audit; no clinical records
        OPERATOR = "operator"  # system health only

    class Status(models.TextChoices):
        PENDING = "pending"  # the contact address is not confirmed yet
        ACTIVE = "active"
        SUSPENDED = "suspended"
        CLOSED = "closed"

    contact = models.CharField(max_length=254)
    contact_verified_at = models.DateTimeField(null=True)
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=10, choices=Role.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    language = models.CharField(max_length=2, choices=settings.LANGUAGES, default="en")
    # Consent to send push tokens, addresses and numbers to message providers, which may be abroad.
    # Codes for signing in are sent either way; a person who refuses still gets messages in the app.
    outside_messages = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=300, blank=True)
    mfa_enabled = models.BooleanField(default=False)
    mfa_last_step = models.BigIntegerField(default=0)
    # Raised to end every web session at once.
    session_epoch = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()
    USERNAME_FIELD = "contact"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["contact"], condition=~models.Q(status="closed"), name="one_open_account_per_contact"
            )
        ]

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    @property
    def is_staff_role(self):
        return self.role in (self.Role.ADMIN, self.Role.OPERATOR)

    def get_session_auth_hash(self):
        return keyed_hash(f"session:{self.password}:{self.session_epoch}")

    def get_session_auth_fallback_hash(self):
        return iter(())

    def set_mfa_secret(self, secret):
        self.mfa_secret = _cipher().encrypt(secret.encode()).decode()

    def get_mfa_secret(self):
        return _cipher().decrypt(self.mfa_secret.encode()).decode()


class AccountEvent(models.Model):
    """The life of an account: created, verified, suspended and so on."""

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="events")
    event = models.CharField(max_length=30)
    by = models.ForeignKey(User, null=True, on_delete=models.PROTECT, related_name="+")
    reason = models.CharField(max_length=500, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class OneTimeCode(models.Model):
    class Purpose(models.TextChoices):
        CONTACT = "contact"
        PASSWORD = "password"
        NEW_CONTACT = "new_contact"

    MAX_ATTEMPTS = 5

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="codes")
    purpose = models.CharField(max_length=12, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64)
    new_contact = models.CharField(max_length=254, blank=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True)


class RecoveryCode(models.Model):
    """Lets someone in once when their authenticator is lost."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=64)
    used_at = models.DateTimeField(null=True)


class ApiSession(models.Model):
    """One signed-in phone. Only hashes of its tokens are stored."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="api_sessions")
    device = models.CharField(max_length=80, blank=True)
    access_hash = models.CharField(max_length=64, unique=True)
    access_expires_at = models.DateTimeField()
    refresh_hash = models.CharField(max_length=64, unique=True)
    refresh_expires_at = models.DateTimeField()
    previous_refresh_hash = models.CharField(max_length=64, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    refreshed_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True)

    @staticmethod
    def hash(token):
        return hashlib.sha256(token.encode()).hexdigest()  # tokens are long and random, so no key is needed

    def issue(self):
        """New tokens for this session. The old ones stop working."""
        access, refresh, now = secrets.token_urlsafe(32), secrets.token_urlsafe(32), timezone.now()
        self.previous_refresh_hash = self.refresh_hash
        self.access_hash, self.refresh_hash = self.hash(access), self.hash(refresh)
        self.access_expires_at = now + settings.ACCESS_TOKEN_LIFE
        self.refresh_expires_at = now + settings.REFRESH_TOKEN_LIFE
        self.refreshed_at = now
        self.save()
        return {"access": access, "access_expires_at": self.access_expires_at, "refresh": refresh}


class DoctorProfile(models.Model):
    class Verification(models.TextChoices):
        INCOMPLETE = "incomplete"  # documents still to be sent
        PENDING = "pending"
        MORE_INFO = "more_info"
        VERIFIED = "verified"
        REJECTED = "rejected"

    user = models.OneToOneField(User, on_delete=models.PROTECT, related_name="doctor")
    legal_name = models.CharField(max_length=120)
    registration_number = models.CharField(max_length=40)
    specialty = models.CharField(max_length=80)
    organizations = models.JSONField(default=list)  # names; a doctor may work in several
    verification = models.CharField(max_length=10, choices=Verification.choices, default=Verification.INCOMPLETE)
    license_expires_on = models.DateField(null=True)
    # Set when a verified doctor changes a professional detail. Access continues until an administrator decides.
    changed_since_verified = models.BooleanField(default=False)

    @property
    def license_expired(self):
        return self.license_expires_on is not None and self.license_expires_on < timezone.localdate()


class DoctorDocument(models.Model):
    class Kind(models.TextChoices):
        LICENSE = "license"
        SPECIALTY = "specialty"
        IDENTITY = "identity"
        OTHER = "other"

    doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name="documents")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    file = models.FileField(upload_to=private_path)
    content_type = models.CharField(max_length=40)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class DoctorVerification(models.Model):
    """One decision by an administrator. Earlier decisions are kept."""

    doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name="decisions")
    decision = models.CharField(max_length=10, choices=DoctorProfile.Verification.choices)
    reason = models.CharField(max_length=500)
    source = models.CharField(max_length=200, blank=True)  # the register or service that was checked
    license_expires_on = models.DateField(null=True)
    decided_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
