from rest_framework import serializers

from .models import (
    Clarification,
    ClinicalNote,
    FieldDefinition,
    NoteVersion,
    Observation,
    ObservationCorrection,
    Photo,
    Submission,
    TreatmentPlan,
)


def person(user):
    """How someone appears on a record: a doctor by legal name."""
    if user is None:
        return None
    name = user.doctor.legal_name if user.role == "doctor" else user.name
    return {"name": name, "role": user.role}


class PersonField(serializers.ReadOnlyField):
    def to_representation(self, user):
        return person(user)


class FieldSerializer(serializers.ModelSerializer):
    class Meta:
        model = FieldDefinition
        fields = ["key", "kind", "part", "type", "label_en", "label_ar", "unit", "choices", "required", "low", "high",
                  "order"]


class PhotoSerializer(serializers.ModelSerializer):
    reading = serializers.SerializerMethodField()
    quality_problems = serializers.SerializerMethodField()

    class Meta:
        model = Photo
        fields = ["id", "category", "number", "uploaded_at", "reading", "quality_problems", "deleted_at"]

    def get_reading(self, photo) -> str | None:
        """queued, running, done or failed; null when this kind of photo is not read."""
        jobs = sorted(photo.jobs.all(), key=lambda job: job.queued_at)
        return jobs[-1].status if jobs else None

    def get_quality_problems(self, photo) -> list[str]:
        results = list(photo.results.all())
        return results[0].quality.get("problems", []) if results else []


class CorrectionSerializer(serializers.ModelSerializer):
    by = PersonField()

    class Meta:
        model = ObservationCorrection
        fields = ["old", "new", "by", "at"]


class ObservationSerializer(serializers.ModelSerializer):
    key = serializers.CharField(source="field.key")
    part = serializers.CharField(source="field.part")
    corrections = CorrectionSerializer(many=True)
    entered_by = PersonField()

    class Meta:
        model = Observation
        fields = ["key", "part", "number", "source", "raw_value", "confidence", "flag", "checked", "value", "unit",
                  "status", "observed_at", "photo", "entered_by", "verified_at", "corrections"]


class ClarificationSerializer(serializers.ModelSerializer):
    doctor = PersonField()
    answered_by = PersonField()

    class Meta:
        model = Clarification
        fields = ["question", "doctor", "asked_at", "answer", "answered_by", "answered_at"]


class SubmissionSummarySerializer(serializers.ModelSerializer):
    sent_by = PersonField()

    class Meta:
        model = Submission
        fields = ["id", "patient", "kind", "status", "date", "uf_ml", "sent_by", "created_at", "confirmed_at",
                  "reviewed_at"]


class SubmissionSerializer(SubmissionSummarySerializer):
    confirmed_by = PersonField()
    reviewed_by = PersonField()
    photos = PhotoSerializer(many=True)
    observations = ObservationSerializer(many=True)
    clarifications = ClarificationSerializer(many=True)
    problems = serializers.SerializerMethodField()

    class Meta(SubmissionSummarySerializer.Meta):
        fields = SubmissionSummarySerializer.Meta.fields + [
            "comment", "confirmed_by", "reviewed_by", "photos", "observations", "clarifications", "problems",
        ]

    def get_problems(self, submission) -> dict | None:
        """While the values are being checked: what is missing, and what deserves a second look."""
        from .services import find_problems

        if submission.status not in ("awaiting_confirmation", "clarification"):
            return None
        missing, warnings = find_problems(submission, list(submission.observations.all()))
        return {"missing": missing, "warnings": warnings}


class StartSerializer(serializers.Serializer):
    client_id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=FieldDefinition.Kind.choices)
    patient = serializers.IntegerField(required=False, help_text="Needed by caregivers with more than one patient.")
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class PhotoUploadSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=Photo.Category.choices)
    number = serializers.IntegerField(min_value=1, max_value=12, default=1)
    photo = serializers.FileField()


class ValueSerializer(serializers.Serializer):
    key = serializers.CharField(max_length=40)
    number = serializers.IntegerField(min_value=0, max_value=12, default=0)
    value = serializers.CharField(max_length=200, allow_blank=True, required=False)
    checked = serializers.BooleanField(required=False)


class ValuesSerializer(serializers.Serializer):
    values = ValueSerializer(many=True, max_length=300)
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True)


class ConfirmSerializer(serializers.Serializer):
    warnings_seen = serializers.BooleanField(default=False)


class GroupSerializer(serializers.Serializer):
    part = serializers.ChoiceField(choices=["cycle", "exchange", "bag"])
    number = serializers.IntegerField(min_value=1, max_value=12)


class QuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)


class AnswerSerializer(serializers.Serializer):
    answer = serializers.CharField(max_length=1000)


class NoteVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = NoteVersion
        fields = ["text", "at"]


class NoteSerializer(serializers.ModelSerializer):
    author = PersonField()
    versions = NoteVersionSerializer(many=True, help_text="Newest first.")

    class Meta:
        model = ClinicalNote
        fields = ["id", "submission", "author", "shared_with_patient", "created_at", "versions"]


class NoteInputSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=5000)
    shared_with_patient = serializers.BooleanField(required=False)
    submission = serializers.UUIDField(required=False, allow_null=True)


class PlanSerializer(serializers.ModelSerializer):
    author = PersonField()

    class Meta:
        model = TreatmentPlan
        fields = ["id", "treatment_type", "text", "starts_on", "author", "at"]


class PlanInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = TreatmentPlan
        fields = ["treatment_type", "text", "starts_on"]
