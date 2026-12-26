"""People and records that the tests share. Everything here is made up."""

import io
import uuid
from datetime import timedelta
from unittest.mock import Mock, patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts import services as accounts
from accounts.models import DoctorProfile, User
from audit.models import AuditLog
from care import services as care
from care.models import Patient, Relationship

PASSWORD = "a long password 1"
YESTERDAY = lambda: (timezone.localdate() - timedelta(days=1)).isoformat()  # noqa: E731


def picture(color="white", size=(80, 60), kind="PNG", name="photo.png", **save):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, kind, **save)
    return SimpleUploadedFile(name, out.getvalue())


def reader(**kwargs):
    """Stands in for the photo reader, which is a separate installation."""
    return patch.dict("sys.modules", {"reader.engine": Mock(read_picture=Mock(**kwargs))})


class Base(TestCase):
    def setUp(self):
        cache.clear()

    def user(self, role, contact=None, **fields):
        contact = contact or f"{role}{User.objects.count()}@example.com"
        user = User(contact=contact, name=fields.pop("name", role.title()), role=role, status="active", **fields)
        user.set_password(PASSWORD)
        user.save()
        return user

    def patient(self, name="Test Patient", **fields):
        user = self.user("patient", name=name)
        return Patient.objects.create(
            user=user, name=name, birth_date="1980-01-01", treatment_type=fields.pop("treatment_type", "capd"), **fields
        )

    def doctor(self, verification="verified", **fields):
        user = self.user("doctor")
        DoctorProfile.objects.create(
            user=user, legal_name=f"Dr Test {user.pk}", registration_number="T-1", specialty="Nephrology",
            organizations=["Test Clinic"], verification=verification,
            **{"license_expires_on": timezone.localdate() + timedelta(days=100), **fields},
        )
        return user

    def link(self, patient, member, status="active", **fields):
        return Relationship.objects.create(
            patient=patient, member=member, role=member.role, status=status,
            expires_at=timezone.now() + timedelta(days=1), **fields,
        )

    def api(self, user=None):
        client = APIClient()
        if user:
            _session, tokens = accounts.start_api_session(user)
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return client

    def ok(self, response, status=200):
        self.assertEqual(response.status_code, status, getattr(response, "data", response))
        return getattr(response, "data", None)

    def refused(self, response, status, code):
        self.assertEqual((response.status_code, response.data.get("code")), (status, code), response.data)
        return response.data

    CAPD = [
        {"key": "capd_fill_volume", "number": 1, "value": "2000"},
        {"key": "capd_drain_volume", "number": 1, "value": "2300"},
        {"key": "capd_fill_volume", "number": 2, "value": "2000"},
        {"key": "capd_drain_volume", "number": 2, "value": "1950"},
    ]

    def start(self, client, kind="capd", status=201, **fields):
        body = {"client_id": str(uuid.uuid4()), "kind": kind, **fields}
        return self.ok(client.post("/api/v1/submissions", body, format="json"), status)

    def typed(self, client, kind="capd", values=None, day=None, **fields):
        """A submission typed by hand and ready to confirm. Returns its address."""
        url = f"/api/v1/submissions/{self.start(client, kind, **fields)['id']}"
        self.ok(client.post(f"{url}/read"))
        date_key = {"capd": "capd_date", "apd": "apd_date", "measurement": "measured_on"}[kind]
        items = [{"key": date_key, "value": day or YESTERDAY()}, *(self.CAPD if values is None else values)]
        self.ok(client.patch(f"{url}/values", {"values": items}, format="json"))
        return url

    def sent(self, client, *args, **kwargs):
        url = self.typed(client, *args, **kwargs)
        self.ok(client.post(f"{url}/confirm", {"warnings_seen": True}, format="json"))
        return url

    def with_photo(self, client, result, category="capd_log", kind="capd"):
        """A submission whose photo was "read" with the given fields: (key, number, raw, confidence)."""
        url = f"/api/v1/submissions/{self.start(client, kind)['id']}"
        self.ok(client.post(f"{url}/photos", {"category": category, "photo": picture()}, format="multipart"), 201)
        answer = {
            "engine": "test", "engine_version": "0", "quality": {}, "lines": [], "seconds": 0.1,
            "fields": [dict(zip(("key", "number", "raw", "confidence"), row)) for row in result],
        }
        with reader(return_value=answer), self.captureOnCommitCallbacks(execute=True):
            self.ok(client.post(f"{url}/read"))
        return url

    def denied(self):
        return AuditLog.objects.filter(outcome="denied").count()


__all__ = ["Base", "PASSWORD", "YESTERDAY", "picture", "reader", "care", "accounts"]
