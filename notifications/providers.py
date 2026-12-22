"""Ways to reach a person outside the app. Choose them with SMS_PROVIDER and PUSH_PROVIDER."""

import json
import logging

import requests
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger("notifications")


class GoneAway(Exception):
    """The address no longer exists, so trying again is pointless."""


class LogSms:
    """For development: writes the message to the log instead of sending it."""

    def send(self, address, text):
        if settings.MESSAGES_TO_LOG:
            logger.info("SMS to %s: %s", address, text)
        else:
            raise RuntimeError("No SMS provider is set up.")


class HttpSms:
    """Posts {"to", "text"} as JSON to SMS_HTTP_URL. Most gateways need only small changes to this."""

    def send(self, address, text):
        headers = {"Authorization": f"Bearer {settings.SMS_HTTP_TOKEN}"}
        requests.post(settings.SMS_HTTP_URL, json={"to": address, "text": text}, headers=headers, timeout=15
                      ).raise_for_status()


class LogPush:
    def send(self, token, text, data):
        if settings.MESSAGES_TO_LOG:
            logger.info("Push: %s", text)
        else:
            raise RuntimeError("No push provider is set up.")


class FcmPush:
    """Firebase Cloud Messaging, HTTP v1."""

    SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

    def __init__(self):
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2 import service_account

        with open(settings.FCM_CREDENTIALS_FILE) as file:
            info = json.load(file)
        credentials = service_account.Credentials.from_service_account_info(info, scopes=[self.SCOPE])
        self.session = AuthorizedSession(credentials)
        self.url = f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send"

    def send(self, token, text, data):
        message = {"token": token, "notification": {"title": "PD Monitor", "body": text}, "data": data}
        reply = self.session.post(self.url, json={"message": message}, timeout=15)
        if reply.status_code == 404:
            raise GoneAway
        reply.raise_for_status()


class Email:
    def send(self, address, text):
        if settings.EMAIL_BACKEND.endswith("console.EmailBackend") and not settings.MESSAGES_TO_LOG:
            raise RuntimeError("No mail server is set up.")  # codes must not end up in the log
        send_mail("PD Monitor", text, None, [address])
