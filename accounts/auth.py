from django.contrib.auth.backends import BaseBackend
from django.utils import timezone
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .models import ApiSession, User


class ContactBackend(BaseBackend):
    """Loads the account on each web request, so a suspension counts at once.
    Passwords are checked by accounts.services.sign_in, not here."""

    def get_user(self, user_id):
        user = User.objects.filter(pk=user_id).first()
        return user if user and user.is_active else None


class TokenAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise AuthenticationFailed(code="signed_out")
        session = (
            ApiSession.objects.select_related("user")
            .filter(access_hash=ApiSession.hash(parts[1].decode("latin-1")), revoked_at=None)
            .filter(access_expires_at__gt=timezone.now())
            .first()
        )
        if session is None or not session.user.is_active:
            raise AuthenticationFailed(code="signed_out")
        return session.user, session


class TokenScheme(OpenApiAuthenticationExtension):
    target_class = TokenAuthentication
    name = "token"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer"}
