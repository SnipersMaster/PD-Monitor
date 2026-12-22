from django.db.models import Prefetch
from django.http import FileResponse, Http404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsDoctor, IsPatientOrCaregiver
from accounts.views import checked
from audit.log import record
from care.policy import get_allowed, patients_of, submissions_of

from . import serializers as s
from . import services
from .models import ClinicalNote, FieldDefinition, Observation, Photo, Submission


def open_submission(request, pk, action="submission_open"):
    return get_allowed(submissions_of(request.user), request, action, "submission", pk=pk)


def full(submission, code=status.HTTP_200_OK):
    """The submission as the apps show it, fetched again in one go."""
    submission = (
        Submission.objects.select_related("sent_by__doctor", "confirmed_by__doctor", "reviewed_by__doctor")
        .prefetch_related(
            Prefetch("observations", Observation.objects.select_related("field", "entered_by__doctor")),
            "observations__corrections__by__doctor", "photos__jobs", "photos__results",
            "clarifications__doctor__doctor", "clarifications__answered_by__doctor",
        ).get(pk=submission.pk)
    )
    return Response(s.SubmissionSerializer(submission).data, status=code)


FULL = {200: s.SubmissionSerializer}


class FieldsView(ListAPIView):
    """Every field, with its labels, unit and range. The apps build their forms from this."""

    queryset = FieldDefinition.objects.filter(active=True)
    serializer_class = s.FieldSerializer
    pagination_class = None


class SubmissionFilter(serializers.Serializer):
    patient = serializers.IntegerField(required=False)
    kind = serializers.ChoiceField(choices=FieldDefinition.Kind.choices, required=False)
    status = serializers.ChoiceField(choices=Submission.Status.choices, required=False)
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)


class SubmissionsView(ListAPIView):
    serializer_class = s.SubmissionSummarySerializer

    def get_permissions(self):
        return [IsPatientOrCaregiver()] if self.request.method == "POST" else super().get_permissions()

    def get_queryset(self):
        filters = SubmissionFilter(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        names = {"since": "date__gte", "until": "date__lte"}
        record("submission_list", self.request)
        return submissions_of(self.request.user).filter(
            **{names.get(k, k): value for k, value in filters.validated_data.items()}
        ).select_related("sent_by__doctor")

    @extend_schema(parameters=[SubmissionFilter])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(request=s.StartSerializer, responses={201: s.SubmissionSerializer, 200: s.SubmissionSerializer})
    def post(self, request):
        """Begin a submission. Then add photos, call `read`, check the values and `confirm`."""
        data = checked(s.StartSerializer, request)
        submission, created = services.start(
            request.user, data["client_id"], data["kind"], data.get("patient"), data["comment"], request
        )
        return full(submission, status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class SubmissionView(APIView):
    @extend_schema(responses=FULL)
    def get(self, request, pk):
        submission = open_submission(request, pk)
        record("submission_open", request, resource=submission, patient=submission.patient)
        return full(submission)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        """Discard a submission that was never sent."""
        if request.user.role == "doctor":
            raise Http404
        services.discard(open_submission(request, pk, "submission_discard"), request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SenderView(APIView):
    permission_classes = [IsPatientOrCaregiver]


class PhotosView(SenderView):
    parser_classes = [MultiPartParser]
    throttle_scope = "photo"

    @extend_schema(request=s.PhotoUploadSerializer, responses={201: s.PhotoSerializer, 200: s.PhotoSerializer})
    def post(self, request, pk):
        """Add one original photo. Sending the same photo again changes nothing."""
        submission = open_submission(request, pk, "photo_upload")
        data = checked(s.PhotoUploadSerializer, request)
        photo, created = services.add_photo(submission, data["category"], data["photo"], data["number"], request)
        return Response(s.PhotoSerializer(photo).data, status=status.HTTP_201_CREATED if created else 200)


class ReadView(SenderView):
    @extend_schema(request=None, responses=FULL)
    def post(self, request, pk):
        """All photos are in: start reading them. Without photos this opens the form for typing."""
        return full(services.finish_photos(open_submission(request, pk, "photos_finish"), request))


class ValuesView(SenderView):
    @extend_schema(request=s.ValuesSerializer, responses=FULL)
    def patch(self, request, pk):
        """Save typed or checked values. Every value that is replaced is kept."""
        data = checked(s.ValuesSerializer, request)
        submission = services.save_values(
            open_submission(request, pk, "values_change"), data["values"], request.user, request, data.get("comment")
        )
        return full(submission)

    @extend_schema(parameters=[s.GroupSerializer], responses=FULL)
    def delete(self, request, pk):
        """Take out a whole exchange, cycle or bag, such as a misread empty line."""
        group = s.GroupSerializer(data=request.query_params)
        group.is_valid(raise_exception=True)
        submission = open_submission(request, pk, "group_remove")
        return full(services.remove_group(submission, **group.validated_data, user=request.user, request=request))


class ConfirmView(SenderView):
    @extend_schema(request=s.ConfirmSerializer, responses={
        **FULL,
        400: OpenApiResponse(description="`not_complete`, with `missing`"),
        409: OpenApiResponse(description="`look_again`, with `warnings`: show them, then send `warnings_seen`"),
    })
    def post(self, request, pk):
        """Confirm the values and send them to the patient's doctors."""
        seen = checked(s.ConfirmSerializer, request)["warnings_seen"]
        return full(services.confirm(open_submission(request, pk, "submission_confirm"), request.user, seen, request))


class AnswerView(SenderView):
    @extend_schema(request=s.AnswerSerializer, responses=FULL)
    def post(self, request, pk):
        text = checked(s.AnswerSerializer, request)["answer"]
        return full(services.answer(open_submission(request, pk, "question_answer"), request.user, text, request))


class ReviewView(APIView):
    permission_classes = [IsDoctor]

    @extend_schema(request=None, responses=FULL)
    def post(self, request, pk):
        return full(services.review(open_submission(request, pk, "submission_review"), request.user, request))


class QuestionView(APIView):
    permission_classes = [IsDoctor]

    @extend_schema(request=s.QuestionSerializer, responses=FULL)
    def post(self, request, pk):
        question = checked(s.QuestionSerializer, request)["question"]
        return full(services.ask(open_submission(request, pk, "question_ask"), request.user, question, request))


def send_photo(request, pk):
    """The picture itself, after the same check as everything else. ?original=1 gives the file as sent."""
    photos = Photo.objects.filter(submission__in=submissions_of(request.user)).select_related("submission__patient")
    photo = get_allowed(photos, request, "photo_open", "photo", pk=pk)
    if photo.deleted_at:
        raise Http404
    original = bool(request.GET.get("original"))
    record("photo_open", request, resource=photo, patient=photo.submission.patient, original=original)
    file, content_type = (photo.file, photo.content_type) if original else (photo.view, "image/jpeg")
    response = FileResponse(file.open(), content_type=content_type)
    response["Cache-Control"] = "private, no-store"
    return response


class PhotoFileView(APIView):
    @extend_schema(responses={(200, "image/jpeg"): bytes})
    def get(self, request, pk):
        return send_photo(request, pk)


# ---- Notes and plans, by patient ----


class PatientRecordView(APIView):
    def patient(self, pk, action):
        return get_allowed(patients_of(self.request.user), self.request, action, "patient", pk=pk)

    def get_permissions(self):
        return [IsDoctor()] if self.request.method in ("POST", "PUT") else super().get_permissions()


class NotesView(PatientRecordView):
    @extend_schema(responses=s.NoteSerializer(many=True))
    def get(self, request, pk):
        """A patient sees only the notes shared with them."""
        patient = self.patient(pk, "note_list")
        record("note_list", request, resource=patient, patient=patient)
        return Response(s.NoteSerializer(services.visible_notes(request.user, patient), many=True).data)

    @extend_schema(request=s.NoteInputSerializer, responses={201: s.NoteSerializer})
    def post(self, request, pk):
        patient, data = self.patient(pk, "note_add"), checked(s.NoteInputSerializer, request)
        submission = None
        if data.get("submission"):
            submission = get_allowed(patient.submissions, request, "note_add", "submission", pk=data["submission"])
        note = services.add_note(
            patient, request.user, data["text"], submission, data.get("shared_with_patient", False), request
        )
        return Response(s.NoteSerializer(note).data, status=status.HTTP_201_CREATED)


class NoteView(PatientRecordView):
    @extend_schema(request=s.NoteInputSerializer, responses=s.NoteSerializer)
    def put(self, request, pk):
        """Amend your own note. Earlier versions stay readable."""
        notes = ClinicalNote.objects.filter(patient__in=patients_of(request.user))
        note, data = get_allowed(notes, request, "note_amend", "note", pk=pk), checked(s.NoteInputSerializer, request)
        note = services.amend_note(note, request.user, data["text"], data.get("shared_with_patient"), request)
        return Response(s.NoteSerializer(note).data)


class PlansView(PatientRecordView):
    @extend_schema(responses=s.PlanSerializer(many=True))
    def get(self, request, pk):
        """The newest plan is the current one."""
        patient = self.patient(pk, "plan_list")
        record("plan_list", request, resource=patient, patient=patient)
        return Response(s.PlanSerializer(patient.plans.select_related("author__doctor"), many=True).data)

    @extend_schema(request=s.PlanInputSerializer, responses={201: s.PlanSerializer})
    def post(self, request, pk):
        patient = self.patient(pk, "plan_add")
        plan = services.add_plan(patient, request.user, request, **checked(s.PlanInputSerializer, request))
        return Response(s.PlanSerializer(plan).data, status=status.HTTP_201_CREATED)
