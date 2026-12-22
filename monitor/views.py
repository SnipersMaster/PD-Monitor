from decimal import Decimal
from statistics import median

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import readings
from .models import AccessEvent, CareLink, Message, Record, User, new_code
from .serializers import (
    AccessEventSerializer,
    EaseSerializer,
    LinkSerializer,
    MeSerializer,
    NoteSerializer,
    RecordFilterSerializer,
    RecordSerializer,
    RecordSummarySerializer,
    RegisterSerializer,
    TextSerializer,
)

PHOTO_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This cannot be done in the current state."


class IsPatient(BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "role", "") == User.Role.PATIENT


class IsDoctor(BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "role", "") == User.Role.DOCTOR


def checked(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer


def visible_records(user):
    return Record.objects.visible_to(user).select_related("patient").prefetch_related("readings")


def number(value):
    return readings.plain(Decimal(value))


def log_access(user, patient_id, action, record=None):
    if user.role == User.Role.DOCTOR:
        AccessEvent.objects.create(
            doctor=user, doctor_name=user.display_name, patient_id=patient_id, action=action, record=record
        )


def signed_in(user, code=status.HTTP_200_OK):
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": MeSerializer(user).data}, status=code)


# ---- Accounts ----


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        User.objects.exists()  # fails if the database is unreachable
        return Response({"status": "ok"})


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "register"

    def post(self, request):
        return signed_in(checked(RegisterSerializer, request.data).save(), status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        user = authenticate(
            request, username=str(request.data.get("username", "")), password=str(request.data.get("password", ""))
        )
        if user is None:
            raise ValidationError({"detail": "Wrong username or password."})
        return signed_in(user)


class LogoutView(APIView):
    """Signs the account out on every device."""

    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(MeSerializer(request.user).data)

    def delete(self, request):
        """Delete the account and, for a patient, every record and photo."""
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class NewCodeView(APIView):
    permission_classes = [IsPatient]

    def post(self, request):
        request.user.code = new_code()
        request.user.save(update_fields=["code"])
        return Response(MeSerializer(request.user).data)


class AccessLogView(ListAPIView):
    """Patients see which doctors opened their records, and when."""

    permission_classes = [IsPatient]
    serializer_class = AccessEventSerializer

    def get_queryset(self):
        return self.request.user.access_events.all()


# ---- Who may see whom ----


class LinksView(APIView):
    def get_permissions(self):
        return [IsDoctor()] if self.request.method == "POST" else [IsAuthenticated()]

    def get_throttles(self):
        self.throttle_scope = "code" if self.request.method == "POST" else None
        return super().get_throttles()

    def get(self, request):
        links = CareLink.objects.filter(Q(patient=request.user) | Q(doctor=request.user))
        links = links.select_related("patient", "doctor").prefetch_related("events").order_by("id")
        return Response(LinkSerializer(links, many=True).data)

    def post(self, request):
        """A doctor asks for access with the patient's code. The patient still has to allow it."""
        code = "".join(str(request.data.get("code", "")).upper().split())
        patient = User.objects.filter(role=User.Role.PATIENT, is_active=True, code=code).first()
        if patient is None:
            raise ValidationError({"code": ["No patient has this code."]})
        with transaction.atomic():
            link, created = CareLink.objects.select_for_update().get_or_create(patient=patient, doctor=request.user)
            if not created and link.status in (CareLink.Status.PENDING, CareLink.Status.ACTIVE):
                raise Conflict("You have already asked this patient.")
            link.set_status(CareLink.Status.PENDING)
        return Response(LinkSerializer(link).data, status=status.HTTP_201_CREATED)


class LinkDecisionView(APIView):
    """The patient allows, declines or stops a doctor's access."""

    permission_classes = [IsPatient]
    DECISIONS = {
        "allow": (CareLink.Status.PENDING, CareLink.Status.ACTIVE),
        "decline": (CareLink.Status.PENDING, CareLink.Status.DECLINED),
        "stop": (CareLink.Status.ACTIVE, CareLink.Status.REVOKED),
    }

    @transaction.atomic
    def post(self, request, pk, decision):
        link = get_object_or_404(CareLink.objects.select_for_update(), pk=pk, patient=request.user)
        needed, result = self.DECISIONS[decision]
        if link.status != needed:
            raise Conflict(f"This request is {link.status}.")
        link.set_status(result)
        return Response(LinkSerializer(link).data)


# ---- Records ----


class RecordsView(ListAPIView):
    serializer_class = RecordSummarySerializer

    def get_permissions(self):
        return [IsPatient()] if self.request.method == "POST" else [IsAuthenticated()]

    def get_queryset(self):
        return checked(RecordFilterSerializer, self.request.query_params).apply(visible_records(self.request.user))

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        for patient_id in {r["patient"] for r in response.data["results"]}:
            log_access(request.user, patient_id, "list")
        return response

    def post(self, request):
        serializer = checked(RecordSerializer, request.data)
        client_id = serializer.validated_data.get("client_id")
        try:
            record, code = serializer.save(patient=request.user), status.HTTP_201_CREATED
        except IntegrityError:
            # The same submission sent again: give back the first one.
            record = Record.objects.filter(patient=request.user, client_id=client_id).first() if client_id else None
            if record is None:
                raise
            code = status.HTTP_200_OK
        return Response(RecordSerializer(record).data, status=code)


class RecordView(APIView):
    def get(self, request, pk):
        record = get_object_or_404(visible_records(request.user).prefetch_related("messages"), pk=pk)
        log_access(request.user, record.patient_id, "record", record)
        return Response(RecordSerializer(record).data)


class PhotoView(APIView):
    parser_classes = [MultiPartParser]

    def get_permissions(self):
        return [IsPatient()] if self.request.method == "PUT" else [IsAuthenticated()]

    def get(self, request, pk):
        record = get_object_or_404(visible_records(request.user).exclude(photo=""), pk=pk)
        log_access(request.user, record.patient_id, "photo", record)
        response = FileResponse(record.photo.open(), content_type=record.photo_type)
        response["Cache-Control"] = "private, no-store"
        return response

    def put(self, request, pk):
        """Attach the original photo. It can be sent once and not replaced."""
        photo = request.FILES.get("photo")
        if photo is None:
            raise ValidationError({"photo": ["Send the picture as a file named photo."]})
        photo_type = self.check(photo)
        with transaction.atomic():
            record = get_object_or_404(Record.objects.select_for_update(), pk=pk, patient=request.user)
            if record.photo:
                raise Conflict("This record already has its photo.")
            record.photo, record.photo_type = photo, photo_type
            record.save(update_fields=["photo", "photo_type"])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def check(photo):
        if photo.size > settings.MAX_PHOTO_BYTES:
            raise ValidationError({"photo": ["The picture is too large."]})
        try:
            with Image.open(photo, formats=list(PHOTO_TYPES)) as image:
                photo_type, (width, height) = PHOTO_TYPES[image.format], image.size
                if width * height > settings.MAX_PHOTO_PIXELS:
                    raise ValueError("too many pixels")
                image.load()
        except Exception:  # Pillow raises many kinds of error on damaged files
            raise ValidationError({"photo": ["This is not a usable JPEG, PNG or WebP picture."]})
        photo.seek(0)
        return photo_type


class RecordActionView(APIView):
    """Adds a message to a record and moves its status. Readings are never touched."""

    serializer_class = TextSerializer
    message_type = None
    new_status = None
    needed_status = None

    @transaction.atomic
    def post(self, request, pk):
        text = checked(self.serializer_class, request.data).validated_data["text"]
        record = get_object_or_404(Record.objects.visible_to(request.user).select_for_update(), pk=pk)
        if self.needed_status and record.status != self.needed_status:
            raise Conflict(f"This record is {record.status}.")
        record.messages.create(
            author=request.user, author_name=request.user.display_name, type=self.message_type, text=text
        )
        record.status = self.new_status
        record.save(update_fields=["status"])
        return Response(RecordSerializer(record).data)


class ReviewView(RecordActionView):
    permission_classes = [IsDoctor]
    serializer_class = NoteSerializer
    message_type = Message.Type.REVIEWED
    new_status = Record.Status.REVIEWED


class QuestionView(RecordActionView):
    permission_classes = [IsDoctor]
    message_type = Message.Type.QUESTION
    new_status = Record.Status.QUESTION


class AnswerView(RecordActionView):
    permission_classes = [IsPatient]
    message_type = Message.Type.ANSWER
    needed_status = Record.Status.QUESTION
    new_status = Record.Status.ANSWERED


class EaseView(APIView):
    permission_classes = [IsPatient]

    def post(self, request, pk):
        ease = checked(EaseSerializer, request.data).validated_data["ease"]
        record = get_object_or_404(request.user.records, pk=pk)
        record.ease = ease
        record.save(update_fields=["ease"])
        return Response({"ease": ease})


# ---- For doctors ----


class PatientsView(APIView):
    permission_classes = [IsDoctor]

    def get(self, request):
        waiting = Q(records__status__in=[Record.Status.SENT, Record.Status.ANSWERED])
        patients = (
            User.objects.filter(
                doctor_links__doctor=request.user, doctor_links__status=CareLink.Status.ACTIVE, is_active=True
            )
            .annotate(last_date=Max("records__date"), to_review=Count("records", filter=waiting))
            .order_by("display_name", "id")
        )
        return Response(
            [{"id": p.id, "name": p.display_name, "last_date": p.last_date, "to_review": p.to_review} for p in patients]
        )


class TrendsView(APIView):
    """Points for the charts, oldest first. Patients may ask for their own."""

    def get(self, request, pk):
        user = request.user
        if user.pk != pk:
            get_object_or_404(
                CareLink, doctor=user, patient=pk, patient__is_active=True, status=CareLink.Status.ACTIVE
            )
        records = checked(RecordFilterSerializer, request.query_params).apply(visible_records(user).filter(patient=pk))
        log_access(user, pk, "trends")
        trends = {"uf": [], "blood_pressure": [], "weight": []}
        for record in records.order_by("date", "created_at"):
            values, point = record.values(), {"record": record.id, "date": record.date}
            uf = readings.ultrafiltration(record.kind, values)
            if uf is not None:
                trends["uf"].append({**point, "ml": uf})
            if record.kind == Record.Kind.VITALS:
                systolic, diastolic = values.get((None, "sys")), values.get((None, "dia"))
                if systolic and diastolic:
                    trends["blood_pressure"].append({**point, "systolic": number(systolic), "diastolic": number(diastolic)})
                if weight := values.get((None, "weight")):
                    trends["weight"].append({**point, "kg": number(weight)})
        return Response(trends)


# ---- Is the concept working? ----


class ResultsView(APIView):
    """How well photo reading went, over the records this person may see.

    Administrators get the totals over everyone; no reading or name is included.
    """

    def get(self, request):
        records = Record.objects.all() if request.user.is_staff else Record.objects.visible_to(request.user)
        counts = {"unchanged": 0, "corrected": 0, "missed": 0}
        groups, seconds = {}, []
        for record in records.filter(how=Record.How.LIVE).prefetch_related("readings"):
            group = groups.setdefault((record.kind, record.digits), {"records": 0, **counts})
            group["records"] += 1
            if record.seconds is not None:
                seconds.append(record.seconds)
            for reading in record.readings.all():
                type_ = readings.field_type(record.kind, reading.group, reading.key)
                if result := readings.outcome(type_, reading.raw, reading.value):
                    group[result] += 1
        return Response(
            {
                "photos": [{"kind": k, "digits": d, **group} for (k, d), group in sorted(groups.items())],
                "median_seconds": median(seconds) if seconds else None,
                "ease": {
                    name: records.filter(ease=value).count() for name, value in [("easy", 1), ("ok", 0), ("hard", -1)]
                },
            }
        )
