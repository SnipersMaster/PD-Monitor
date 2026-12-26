"""The internal address for the photo-reading worker. Each token opens one job, until it is finished.
Nginx never forwards here (deploy/nginx)."""

from django.http import FileResponse, Http404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.authentication import get_authorization_header
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import ApiSession
from accounts.views import checked

from . import services
from .models import ReadingJob


class FieldSerializer(serializers.Serializer):
    key = serializers.CharField(max_length=40)
    number = serializers.IntegerField(min_value=0, max_value=12)
    raw = serializers.CharField(max_length=200, allow_blank=True)
    confidence = serializers.FloatField(min_value=0, max_value=1)


class ResultSerializer(serializers.Serializer):
    engine = serializers.CharField(max_length=60)
    engine_version = serializers.CharField(max_length=60)
    quality = serializers.DictField()
    lines = serializers.ListField(child=serializers.DictField(), max_length=500)
    fields_ = FieldSerializer(many=True)
    seconds = serializers.FloatField(min_value=0)

    def get_fields(self):  # "fields" is taken by the serializer itself
        fields = super().get_fields()
        fields["fields"] = fields.pop("fields_")
        return fields


class FailureSerializer(serializers.Serializer):
    error = serializers.CharField(max_length=200)
    again = serializers.BooleanField()


@extend_schema(exclude=True)
class JobView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def job(self, pk):
        scheme, _space, token = get_authorization_header(self.request).decode("latin-1").partition(" ")
        job = ReadingJob.objects.select_related("photo__submission", "profile").filter(
            pk=pk, token_hash=ApiSession.hash(token), status__in=services.UNFINISHED
        ).first()
        if scheme != "Job" or job is None:
            raise Http404
        return job


class StartView(JobView):
    def post(self, request, pk):
        job = self.job(pk)
        job.status, job.started_at = ReadingJob.Status.RUNNING, timezone.now()
        job.save(update_fields=["status", "started_at"])
        return Response({"category": job.photo.category, "layout": job.profile.layout})


class JobPhotoView(JobView):
    def get(self, request, pk):
        return FileResponse(self.job(pk).photo.file.open(), content_type="application/octet-stream")


class ResultView(JobView):
    def post(self, request, pk):
        job = self.job(pk)
        services.take_result(job, checked(ResultSerializer, request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class FailureView(JobView):
    def post(self, request, pk):
        job = self.job(pk)
        services.fail(job, **checked(FailureSerializer, request))
        return Response(status=status.HTTP_204_NO_CONTENT)
