from django.conf import settings
from django.db import models


class Notification(models.Model):
    """A message in the app. It names what is waiting, never a reading or a patient."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30)
    resource_type = models.CharField(max_length=40, blank=True)
    resource_id = models.CharField(max_length=40, blank=True)
    at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-id"]


class DeviceToken(models.Model):
    """A phone that receives push messages."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="device_tokens")
    token = models.CharField(max_length=300, unique=True)
    updated_at = models.DateTimeField(auto_now=True)


class Delivery(models.Model):
    """One attempt to reach a person outside the app, with its result."""

    class Channel(models.TextChoices):
        PUSH = "push"
        SMS = "sms"
        EMAIL = "email"

    class Status(models.TextChoices):
        WAITING = "waiting"
        SENT = "sent"
        FAILED = "failed"

    MAX_ATTEMPTS = 5

    notification = models.ForeignKey(Notification, null=True, on_delete=models.CASCADE, related_name="deliveries")
    channel = models.CharField(max_length=5, choices=Channel.choices)
    address = models.CharField(max_length=300)
    kind = models.CharField(max_length=30)
    language = models.CharField(max_length=2)
    # Holds a sign-in code only until it is sent.
    secret = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.WAITING)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_try_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True)
