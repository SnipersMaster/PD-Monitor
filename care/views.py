from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPatient, role_permission
from accounts.services import qr_svg
from accounts.views import checked
from audit.log import record

from . import serializers as s
from . import services
from .models import Relationship
from .policy import get_allowed, patients_of


class MyPatientView(APIView):
    permission_classes = [IsPatient]

    @extend_schema(responses=s.PatientSerializer)
    def get(self, request):
        return Response(s.PatientSerializer(request.user.patient).data)

    @extend_schema(request=s.PatientUpdateSerializer(partial=True), responses=s.PatientSerializer)
    def patch(self, request):
        """Earlier values are kept and shown to the patient's doctors."""
        serializer = s.PatientUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        patient = services.update_patient(request.user.patient, serializer.validated_data, request.user, request)
        return Response(s.PatientSerializer(patient).data)


class PatientsView(ListAPIView):
    """Patients who allow this doctor. `search` looks only inside that list."""

    permission_classes = [role_permission("doctor")]
    serializer_class = s.PatientSerializer

    def get_queryset(self):
        patients = patients_of(self.request.user).order_by("name", "pk")
        search = self.request.query_params.get("search", "").strip()
        record("patient_list", self.request)
        return patients.filter(name__icontains=search) if search else patients


class PatientView(APIView):
    @extend_schema(responses=s.PatientSerializer)
    def get(self, request, pk):
        patient = get_allowed(patients_of(request.user), request, "patient_open", "patient", pk=pk)
        record("patient_open", request, resource=patient, patient=patient)
        changes = s.PatientChangeSerializer(patient.changes.all(), many=True).data
        return Response({**s.PatientSerializer(patient).data, "changes": changes})


class InvitationsView(APIView):
    permission_classes = [IsPatient]

    @extend_schema(responses=s.InvitationSerializer(many=True))
    def get(self, request):
        waiting = request.user.patient.invitations.filter(
            used_at=None, cancelled_at=None, expires_at__gt=timezone.now()
        )
        return Response(s.InvitationSerializer(waiting, many=True).data)

    @extend_schema(request=s.InvitationSerializer, responses={201: s.NewInvitationSerializer})
    def post(self, request):
        """Make a one-time code for a doctor or a caregiver."""
        role = checked(s.InvitationSerializer, request)["role"]
        invitation, code = services.invite(request.user.patient, role, request)
        data = {**s.InvitationSerializer(invitation).data, "code": code, "qr_svg": qr_svg(code)}
        return Response(data, status=status.HTTP_201_CREATED)


class InvitationView(APIView):
    permission_classes = [IsPatient]

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.cancel_invitation(get_object_or_404(request.user.patient.invitations, pk=pk), request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RelationshipsView(ListAPIView):
    """Everyone this patient allowed or was asked by; or, for a doctor or caregiver, their patients."""

    serializer_class = s.RelationshipSerializer
    pagination_class = None

    def get_queryset(self):
        user = self.request.user
        links = Relationship.objects.filter(patient__user=user) if user.role == "patient" else user.relationships.all()
        return links.select_related("patient", "member__doctor").prefetch_related("consents")


class UseInvitationView(APIView):
    permission_classes = [role_permission("doctor", "caregiver")]
    throttle_scope = "code"

    @extend_schema(request=s.UseInvitationSerializer, responses={201: s.RelationshipSerializer})
    def post(self, request):
        """Enter a patient's code. Nothing is visible until the patient approves."""
        link = services.use_invitation(request.user, **checked(s.UseInvitationSerializer, request), request=request)
        data = s.RelationshipSerializer(link, context={"request": request}).data
        return Response(data, status=status.HTTP_201_CREATED)


class RelationshipView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        """End access: the patient revokes it, or the doctor or caregiver leaves."""
        if request.user.role == "patient":
            services.revoke(request.user.patient, pk, request)
        else:
            services.leave(request.user, pk, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class DecisionView(APIView):
    permission_classes = [IsPatient]
    approve = None

    @extend_schema(request=s.ApproveSerializer, responses=s.RelationshipSerializer)
    def post(self, request, pk):
        may_confirm = checked(s.ApproveSerializer, request)["may_confirm"]
        link = services.decide(request.user.patient, pk, self.approve, request, may_confirm)
        return Response(s.RelationshipSerializer(link, context={"request": request}).data)
