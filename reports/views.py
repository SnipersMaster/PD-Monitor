import csv

from django.http import StreamingHttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.log import record
from care.policy import get_allowed, patients_of

from . import data


class PeriodSerializer(serializers.Serializer):
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)


def period(params):
    serializer = PeriodSerializer(data=params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class TrendsView(APIView):
    @extend_schema(parameters=[PeriodSerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request, pk):
        """`ultrafiltration`, `blood_pressure`, `weight` and `temperature`, oldest first. Confirmed values only."""
        patient = get_allowed(patients_of(request.user), request, "trends_open", "patient", pk=pk)
        record("trends_open", request, resource=patient, patient=patient)
        return Response(data.trends(patient, **period(request.query_params)))


class Echo:
    def write(self, value):
        return value


def csv_response(header, rows, name):
    writer = csv.writer(Echo())
    # The mark at the start makes Excel read Arabic text correctly.
    lines = (writer.writerow([data.safe_cell(c) for c in row]) for row in _with_header(header, rows))
    response = StreamingHttpResponse(_marked(lines), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    return response


def _with_header(header, rows):
    yield header
    yield from rows


def _marked(lines):
    yield "\ufeff"
    yield from lines


def export_patient(request, pk, since=None, until=None):
    patient = get_allowed(patients_of(request.user), request, "report_export", "patient", pk=pk)
    record("report_export", request, resource=patient, patient=patient, since=str(since or ""), until=str(until or ""))
    return csv_response(data.EXPORT_HEADER, data.export_rows(patient, since, until), f"patient-{patient.pk}")


class ExportView(APIView):
    @extend_schema(parameters=[PeriodSerializer], responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request, pk):
        """Every confirmed value as a CSV file."""
        return export_patient(request, pk, **period(request.query_params))
