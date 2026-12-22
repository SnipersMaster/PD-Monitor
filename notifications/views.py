from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.views import checked

from .models import DeviceToken, Notification
from .texts import text_for


class NotificationSerializer(serializers.ModelSerializer):
    text = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ["id", "kind", "text", "resource_type", "resource_id", "at", "read_at"]

    def get_text(self, note) -> str:
        return text_for(note.kind, note.user.language)


class NotificationsView(ListAPIView):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        notes = self.request.user.notifications.select_related("user")
        return notes.filter(read_at=None) if self.request.query_params.get("unread") else notes


class ReadSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), max_length=200)


class ReadView(APIView):
    @extend_schema(request=ReadSerializer, responses={204: None})
    def post(self, request):
        ids = checked(ReadSerializer, request)["ids"]
        request.user.notifications.filter(pk__in=ids, read_at=None).update(read_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeviceSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=300)


class DeviceView(APIView):
    @extend_schema(request=DeviceSerializer, responses={204: None})
    def put(self, request):
        """Register this phone for push messages. Sent only if the person agreed to outside messages."""
        token = checked(DeviceSerializer, request)["token"]
        # A phone that changes hands must stop receiving the earlier person's messages.
        DeviceToken.objects.update_or_create(token=token, defaults={"user": request.user})
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=DeviceSerializer, responses={204: None})
    def delete(self, request):
        request.user.device_tokens.filter(token=checked(DeviceSerializer, request)["token"]).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
