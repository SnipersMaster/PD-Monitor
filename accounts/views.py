from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.log import record
from config.errors import Problem

from . import serializers as s
from . import services
from .permissions import IsDoctor

NO_CONTENT = status.HTTP_204_NO_CONTENT


def checked(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class OpenView(APIView):
    """Used before signing in, so it is limited by address."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "account"


def signed_in(user, device):
    _session, tokens = services.start_api_session(user, device)
    return Response({**tokens, "user": s.MeSerializer(user).data})


class RegisterView(OpenView):
    @extend_schema(request=s.RegisterSerializer, responses={202: None})
    def post(self, request):
        """Always answers 202. A code goes to the contact address; confirm it with `verify`."""
        services.register(**checked(s.RegisterSerializer, request))
        return Response(status=status.HTTP_202_ACCEPTED)


class ResendCodeView(OpenView):
    @extend_schema(request=s.ContactSerializer, responses={202: None})
    def post(self, request):
        services.resend_code(checked(s.ContactSerializer, request)["contact"])
        return Response(status=status.HTTP_202_ACCEPTED)


class VerifyView(OpenView):
    @extend_schema(request=s.VerifySerializer, responses=s.SignedInSerializer)
    def post(self, request):
        data = checked(s.VerifySerializer, request)
        return signed_in(services.verify_contact(data["contact"], data["password"], data["code"]), data["device"])


class SignInView(OpenView):
    @extend_schema(request=s.SignInSerializer, responses=s.SignedInSerializer)
    def post(self, request):
        """Answers `otp_required` when the account has two-step sign-in; send again with `otp`."""
        data = checked(s.SignInSerializer, request)
        user = services.sign_in(data["contact"], data["password"], data["otp"], request)
        if user.is_staff_role:
            raise Problem("use_web", _("Administrators sign in on the web console."), 403)
        return signed_in(user, data["device"])


class RefreshView(OpenView):
    @extend_schema(request=s.RefreshSerializer, responses=s.TokensSerializer)
    def post(self, request):
        """Exchange the refresh token for new tokens. Each refresh token works once."""
        return Response(services.refresh_api_session(checked(s.RefreshSerializer, request)["refresh"]))


class RequestResetView(OpenView):
    @extend_schema(request=s.ContactSerializer, responses={202: None})
    def post(self, request):
        services.request_password_reset(checked(s.ContactSerializer, request)["contact"])
        return Response(status=status.HTTP_202_ACCEPTED)


class ResetView(OpenView):
    @extend_schema(request=s.ResetSerializer, responses={204: None})
    def post(self, request):
        services.reset_password(**checked(s.ResetSerializer, request), request=request)
        return Response(status=NO_CONTENT)


class SignOutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        request.auth.revoked_at = timezone.now()
        request.auth.save(update_fields=["revoked_at"])
        record("sign_out", request)
        return Response(status=NO_CONTENT)


class MeView(RetrieveUpdateAPIView):
    serializer_class = s.MeSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class SessionsView(ListAPIView):
    serializer_class = s.ApiSessionSerializer
    pagination_class = None

    def get_queryset(self):
        return self.request.user.api_sessions.filter(revoked_at=None, refresh_expires_at__gt=timezone.now())

    @extend_schema(responses={204: None})
    def delete(self, request):
        """Sign out everywhere, this phone included."""
        services.end_all_sessions(request.user)
        record("sign_out_everywhere", request)
        return Response(status=NO_CONTENT)


class SessionView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        session = get_object_or_404(request.user.api_sessions, pk=pk, revoked_at=None)
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
        return Response(status=NO_CONTENT)


class ChangePasswordView(APIView):
    throttle_scope = "account"

    @extend_schema(request=s.ChangePasswordSerializer, responses={204: None})
    def post(self, request):
        """Also signs out every device."""
        data = checked(s.ChangePasswordSerializer, request)
        services.change_password(request.user, data["old_password"], data["new_password"], request)
        return Response(status=NO_CONTENT)


class ChangeContactView(APIView):
    throttle_scope = "account"

    @extend_schema(request=s.ChangeContactSerializer, responses={202: None})
    def post(self, request):
        """Send a code to the new address. The old one stays until the code is confirmed."""
        data = checked(s.ChangeContactSerializer, request)
        services.request_contact_change(request.user, data["password"], data["contact"])
        return Response(status=status.HTTP_202_ACCEPTED)


class ConfirmContactView(APIView):
    throttle_scope = "account"

    @extend_schema(request=s.CodeSerializer, responses={204: None})
    def post(self, request):
        services.confirm_contact_change(request.user, checked(s.CodeSerializer, request)["code"], request)
        return Response(status=NO_CONTENT)


class MfaView(APIView):
    throttle_scope = "account"

    @extend_schema(request=None, responses=s.MfaSetupSerializer)
    def post(self, request):
        """Start two-step sign-in. It is on only after `me/mfa/confirm`."""
        return Response(services.start_mfa(request.user))

    @extend_schema(request=s.ConfirmPasswordSerializer, responses={204: None})
    def delete(self, request):
        services.turn_off_mfa(request.user, checked(s.ConfirmPasswordSerializer, request)["password"], request)
        return Response(status=NO_CONTENT)


class ConfirmMfaView(APIView):
    throttle_scope = "account"

    @extend_schema(request=s.CodeSerializer, responses=s.RecoveryCodesSerializer)
    def post(self, request):
        code = checked(s.CodeSerializer, request)["code"]
        return Response({"recovery_codes": services.confirm_mfa(request.user, code, request)})


class CloseAccountView(APIView):
    throttle_scope = "account"

    @extend_schema(request=s.ConfirmPasswordSerializer, responses={204: None})
    def post(self, request):
        """Ends the account and everyone's access. Health records are kept for their retention period."""
        services.close_account(request.user, checked(s.ConfirmPasswordSerializer, request)["password"], request)
        return Response(status=NO_CONTENT)


class DoctorProfileView(RetrieveUpdateAPIView):
    permission_classes = [IsDoctor]
    serializer_class = s.DoctorProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user.doctor

    def perform_update(self, serializer):
        services.update_doctor(serializer.instance, serializer.validated_data, self.request)


class DoctorDocumentsView(APIView):
    permission_classes = [IsDoctor]
    parser_classes = [MultiPartParser]
    throttle_scope = "photo"

    @extend_schema(request=s.DocumentUploadSerializer, responses={201: s.DocumentSerializer})
    def post(self, request):
        """Send a license or certificate (picture or PDF). The first one asks for verification."""
        data = checked(s.DocumentUploadSerializer, request)
        document = services.add_document(request.user.doctor, data["kind"], data["file"], request)
        return Response(s.DocumentSerializer(document).data, status=status.HTTP_201_CREATED)
