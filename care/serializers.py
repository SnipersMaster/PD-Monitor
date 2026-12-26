from rest_framework import serializers

from accounts.serializers import PatientDetailsSerializer

from .models import ConsentRecord, Invitation, Patient, PatientChange, Relationship


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = ["id", "name", "birth_date", "treatment_type", "cycler_model"]


class PatientUpdateSerializer(PatientDetailsSerializer):
    name = serializers.CharField(max_length=120)


class PatientChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientChange
        fields = ["field", "old", "new", "at"]


class InvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invitation
        fields = ["id", "role", "created_at", "expires_at"]
        read_only_fields = ["created_at", "expires_at"]


class NewInvitationSerializer(InvitationSerializer):
    code = serializers.CharField(help_text="Shown only in this answer.")
    qr_svg = serializers.CharField(help_text="The same code as a QR picture.")

    class Meta(InvitationSerializer.Meta):
        fields = InvitationSerializer.Meta.fields + ["code", "qr_svg"]


class UseInvitationSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)
    organization = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsentRecord
        fields = ["event", "at"]


class MemberSerializer(serializers.Serializer):
    """What a patient sees about someone who asks for access."""

    name = serializers.SerializerMethodField()
    specialty = serializers.SerializerMethodField()
    organization = serializers.SerializerMethodField()
    verified = serializers.SerializerMethodField()

    def get_name(self, link) -> str:
        return link.member.doctor.legal_name if link.role == "doctor" else link.member.name

    def get_specialty(self, link) -> str | None:
        return link.member.doctor.specialty if link.role == "doctor" else None

    def get_organization(self, link) -> str:
        return link.organization

    def get_verified(self, link) -> bool | None:
        return link.member.doctor.verification == "verified" if link.role == "doctor" else None


class RelationshipSerializer(serializers.ModelSerializer):
    member = MemberSerializer(source="*")
    patient_name = serializers.SerializerMethodField()
    history = ConsentSerializer(source="consents", many=True)

    class Meta:
        model = Relationship
        fields = ["id", "role", "status", "scope", "may_confirm", "patient", "patient_name", "member",
                  "requested_at", "expires_at", "decided_at", "ended_at", "history"]

    def get_patient_name(self, link) -> str | None:
        # Until the patient approves, the other side learns nothing about them.
        own = self.context["request"].user.pk == link.patient.user_id
        return link.patient.name if own or link.status == Relationship.Status.ACTIVE else None


class ApproveSerializer(serializers.Serializer):
    may_confirm = serializers.BooleanField(
        required=False, allow_null=True, default=None, help_text="Caregivers only: may confirm values for the patient."
    )
