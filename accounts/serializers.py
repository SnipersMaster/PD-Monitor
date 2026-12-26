from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework import serializers

from .contacts import clean_contact
from .models import ApiSession, DoctorDocument, DoctorProfile, DoctorVerification, User


class ContactField(serializers.CharField):
    def to_internal_value(self, data):
        try:
            return clean_contact(super().to_internal_value(data))
        except ValidationError as error:
            raise serializers.ValidationError(error.messages)


class PasswordField(serializers.CharField):
    def __init__(self, **kwargs):
        super().__init__(write_only=True, max_length=128, trim_whitespace=False, **kwargs)


class DoctorDetailsSerializer(serializers.ModelSerializer):
    organizations = serializers.ListField(child=serializers.CharField(max_length=120), min_length=1, max_length=5)

    class Meta:
        model = DoctorProfile
        fields = ["legal_name", "registration_number", "specialty", "organizations"]


class PatientDetailsSerializer(serializers.Serializer):
    birth_date = serializers.DateField()
    treatment_type = serializers.ChoiceField(choices=["apd", "capd"])
    cycler_model = serializers.CharField(max_length=80, required=False, allow_blank=True)

    def validate_birth_date(self, born):
        today = timezone.localdate()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        if born > today or age > 120:
            raise serializers.ValidationError(_("Check this date."))
        if age < settings.MINIMUM_PATIENT_AGE:
            raise serializers.ValidationError(
                _("Patients must be at least %(age)s years old.") % {"age": settings.MINIMUM_PATIENT_AGE}
            )
        return born


class RegisterSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=["patient", "caregiver", "doctor"])
    contact = ContactField(max_length=254)
    password = PasswordField()
    name = serializers.CharField(max_length=120)
    language = serializers.ChoiceField(choices=settings.LANGUAGES, default="en")
    outside_messages = serializers.BooleanField(
        default=False, help_text="Consent to send contact details and push tokens to message providers."
    )
    patient = PatientDetailsSerializer(required=False)
    doctor = DoctorDetailsSerializer(required=False)

    def validate(self, data):
        for role in ("patient", "doctor"):
            if data["role"] == role and role not in data:
                raise serializers.ValidationError({role: [_("This field is required.")]})
            if data["role"] != role:
                data.pop(role, None)
        return data


class ContactSerializer(serializers.Serializer):
    contact = ContactField(max_length=254)


class VerifySerializer(ContactSerializer):
    password = PasswordField()
    code = serializers.CharField(max_length=10)
    device = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")


class SignInSerializer(ContactSerializer):
    password = PasswordField()
    otp = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    device = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField(max_length=100)


class ResetSerializer(ContactSerializer):
    code = serializers.CharField(max_length=10)
    password = PasswordField()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = PasswordField()
    new_password = PasswordField()


class ChangeContactSerializer(ContactSerializer):
    password = PasswordField()


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)


class ConfirmPasswordSerializer(serializers.Serializer):
    password = PasswordField()


class MeSerializer(serializers.ModelSerializer):
    verification = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "role", "name", "contact", "language", "outside_messages", "mfa_enabled", "status",
                  "verification"]
        read_only_fields = ["role", "contact", "mfa_enabled", "status"]

    def get_verification(self, user) -> str | None:
        return user.doctor.verification if user.role == User.Role.DOCTOR else None


class TokensSerializer(serializers.Serializer):
    access = serializers.CharField()
    access_expires_at = serializers.DateTimeField()
    refresh = serializers.CharField()


class SignedInSerializer(TokensSerializer):
    user = MeSerializer()


class ApiSessionSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()

    class Meta:
        model = ApiSession
        fields = ["id", "device", "created_at", "refreshed_at", "current"]

    def get_current(self, session) -> bool:
        return session.pk == getattr(self.context["request"].auth, "pk", None)


class MfaSetupSerializer(serializers.Serializer):
    secret = serializers.CharField()
    uri = serializers.CharField()
    qr_svg = serializers.CharField()


class RecoveryCodesSerializer(serializers.Serializer):
    recovery_codes = serializers.ListField(child=serializers.CharField())


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = DoctorDocument
        fields = ["id", "kind", "content_type", "uploaded_at"]


class DocumentUploadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=DoctorDocument.Kind.choices)
    file = serializers.FileField()


class DecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DoctorVerification
        fields = ["decision", "reason", "at"]


class DoctorProfileSerializer(DoctorDetailsSerializer):
    documents = DocumentSerializer(many=True, read_only=True)
    decisions = DecisionSerializer(many=True, read_only=True)

    class Meta(DoctorDetailsSerializer.Meta):
        fields = DoctorDetailsSerializer.Meta.fields + [
            "verification", "license_expires_on", "changed_since_verified", "documents", "decisions",
        ]
        read_only_fields = ["verification", "license_expires_on", "changed_since_verified"]
