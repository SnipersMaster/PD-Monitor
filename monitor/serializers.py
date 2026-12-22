from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from . import readings
from .models import AccessEvent, CareLink, CareLinkEvent, Message, Reading, Record, User


class RegisterSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="display_name", max_length=40)
    role = serializers.ChoiceField(choices=User.Role.choices)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)

    class Meta:
        model = User
        fields = ["username", "password", "name", "role"]

    def validate(self, data):
        try:
            validate_password(data["password"], User(username=data["username"], display_name=data["display_name"]))
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages})
        return data

    def create(self, data):
        return User.objects.create_user(**data)


class MeSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="display_name")

    class Meta:
        model = User
        fields = ["id", "username", "name", "role", "code"]


class LinkEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = CareLinkEvent
        fields = ["status", "at"]


class LinkSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.display_name")
    doctor_name = serializers.CharField(source="doctor.display_name")
    history = LinkEventSerializer(source="events", many=True)

    class Meta:
        model = CareLink
        fields = ["id", "patient", "patient_name", "doctor", "doctor_name", "status", "history"]


class ReadingSerializer(serializers.ModelSerializer):
    group = serializers.IntegerField(min_value=0, max_value=readings.MAX_EXCHANGES - 1, allow_null=True, default=None)
    # "I have looked at this": needed for every value the photo reader was not certain of.
    checked = serializers.BooleanField(write_only=True, default=False)

    class Meta:
        model = Reading
        fields = ["group", "key", "raw", "state", "value", "checked"]


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["type", "author_name", "text", "at"]


class RecordSummarySerializer(serializers.ModelSerializer):
    uf = serializers.SerializerMethodField()
    has_photo = serializers.SerializerMethodField()

    class Meta:
        model = Record
        fields = ["id", "patient", "kind", "date", "status", "how", "uf", "has_photo", "created_at"]

    def get_uf(self, record):
        return readings.ultrafiltration(record.kind, record.values())

    def get_has_photo(self, record):
        return bool(record.photo)


class RecordSerializer(RecordSummarySerializer):
    readings = ReadingSerializer(many=True)
    messages = MessageSerializer(many=True, read_only=True)
    mismatches = serializers.SerializerMethodField()

    class Meta(RecordSummarySerializer.Meta):
        fields = RecordSummarySerializer.Meta.fields + [
            "client_id", "digits", "comment", "seconds", "ease", "readings", "mismatches", "messages",
        ]
        read_only_fields = ["patient", "date", "status", "ease", "created_at"]

    def get_mismatches(self, record):
        return readings.mismatches(record.values())

    def validate(self, data):
        kind, typed = data["kind"], data["how"] == Record.How.TYPED
        errors, seen, values = [], set(), {}
        for item in data["readings"]:
            group, key = item["group"], item["key"]
            where = key if group is None else f"{key} (exchange {group + 1})"
            type_ = readings.field_type(kind, group, key)
            if type_ is None:
                errors.append(f"{where}: not a field of this kind of record.")
                continue
            if (group, key) in seen:
                errors.append(f"{where}: sent twice.")
                continue
            seen.add((group, key))
            if typed and item.get("raw") is not None:
                errors.append(f"{where}: a typed record has nothing read from a photo.")
            try:
                item["value"] = readings.normalise(type_, item.get("value", ""))
            except ValueError as error:
                errors.append(f"{where}: {error}")
                continue
            if item["state"] in (Reading.State.UNSURE, Reading.State.UNREADABLE) and not item["checked"]:
                errors.append(f"{where}: the patient has not checked this value.")
            if item["value"]:
                values[group, key] = item["value"]
        if not errors and (None, "date") not in values:
            errors.append("date: required.")
        if not errors and len(values) == 1:
            errors.append("Enter at least one reading besides the date.")
        if errors:
            raise serializers.ValidationError({"readings": errors})
        data["date"] = values[None, "date"]
        return data

    @transaction.atomic
    def create(self, data):
        items = data.pop("readings")
        record = Record.objects.create(**data)
        for item in items:
            del item["checked"]
        Reading.objects.bulk_create(Reading(record=record, **item) for item in items)
        return Record.objects.get(pk=record.pk)


class TextSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=500)


class NoteSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=500, allow_blank=True, default="")


class EaseSerializer(serializers.Serializer):
    ease = serializers.ChoiceField(choices=[-1, 0, 1])


class RecordFilterSerializer(serializers.Serializer):
    patient = serializers.IntegerField(required=False)
    kind = serializers.ChoiceField(choices=Record.Kind.choices, required=False)
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)

    def apply(self, records):
        lookups = {"patient": "patient", "kind": "kind", "since": "date__gte", "until": "date__lte"}
        return records.filter(**{lookups[k]: v for k, v in self.validated_data.items()})


class AccessEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccessEvent
        fields = ["doctor_name", "action", "record", "at"]
