"""Who can see what. The first class holds the access scenarios the requirements ask for (12.2)."""

import uuid
from datetime import timedelta

import pyotp
from django.test import override_settings
from django.utils import timezone

from audit.models import AuditLog
from care.models import Relationship
from records.models import ClinicalNote, Photo, Submission

from .base import PASSWORD, Base, accounts, care, picture


class AccessScenarios(Base):
    def setUp(self):
        super().setUp()
        self.p, self.other = self.patient("First Patient"), self.patient("Second Patient")
        self.doc = self.doctor()
        self.mine, self.d = self.api(self.p.user), self.api(self.doc)
        self.url = self.sent(self.mine)

    def assert_no_access(self, client):
        self.assertEqual(client.get(f"/api/v1/patients/{self.p.pk}").status_code, 404)
        self.assertEqual(client.get(self.url).status_code, 404)
        self.assertEqual(client.get("/api/v1/submissions").data["results"], [])

    def test_unverified_doctor_cannot_request_or_see(self):
        for state in ("incomplete", "pending", "more_info", "rejected"):
            doc = self.doctor(state)
            _invitation, code = care.invite(self.p, "doctor")
            response = self.api(doc).post("/api/v1/invitations/use", {"code": code}, format="json")
            self.refused(response, 403, "not_verified")
            self.link(self.p, doc)  # even a link that should not exist gives nothing
            self.assert_no_access(self.api(doc))

    def test_verified_doctor_without_relationship(self):
        self.assert_no_access(self.d)
        self.assertGreaterEqual(self.denied(), 2)

    def test_pending_and_declined_requests_give_nothing(self):
        _invitation, code = care.invite(self.p, "doctor")
        asked = self.ok(self.d.post("/api/v1/invitations/use", {"code": code}, format="json"), 201)
        self.assertIsNone(asked["patient_name"])
        self.assert_no_access(self.d)
        self.ok(self.mine.post(f"/api/v1/relationships/{asked['id']}/decline", {}, format="json"))
        self.assert_no_access(self.d)

    def test_approved_doctor_sees_only_that_patient(self):
        _invitation, code = care.invite(self.p, "doctor")
        asked = self.ok(self.d.post("/api/v1/invitations/use", {"code": code.lower()}, format="json"), 201)
        self.ok(self.mine.post(f"/api/v1/relationships/{asked['id']}/approve", {}, format="json"))
        self.ok(self.d.get(self.url))
        names = [p["name"] for p in self.ok(self.d.get("/api/v1/patients"))["results"]]
        self.assertEqual(names, ["First Patient"])
        self.assertEqual(self.d.get("/api/v1/patients?search=Second").data["results"], [])
        self.assertEqual(self.d.get(f"/api/v1/patients/{self.other.pk}").status_code, 404)

    def test_revoked_doctor_loses_access_at_once(self):
        link = self.link(self.p, self.doc)
        self.ok(self.d.get(self.url))
        self.assertEqual(self.mine.delete(f"/api/v1/relationships/{link.pk}").status_code, 204)
        self.assert_no_access(self.d)
        self.assertEqual(link.consents.last().event, "revoked")

    def test_suspended_doctor(self):
        self.link(self.p, self.doc)
        admin = self.user("admin")
        accounts.suspend(self.doc, admin, "test")
        self.assertEqual(self.d.get(self.url).status_code, 401)
        self.refused(self.api().post("/api/v1/account/sign-in", {"contact": self.doc.contact, "password": PASSWORD},
                                     format="json"), 403, "suspended")
        accounts.reactivate(self.doc, admin, "test")
        self.assertEqual(self.d.get(self.url).status_code, 401)  # old sessions stay closed
        self.ok(self.api(self.doc).get(self.url))

    def test_expired_license(self):
        self.link(self.p, self.doc)
        self.doc.doctor.license_expires_on = timezone.localdate() - timedelta(days=1)
        self.doc.doctor.save()
        self.assert_no_access(self.d)

    def test_other_patient(self):
        client = self.api(self.other.user)
        self.assertEqual(client.get(self.url).status_code, 404)
        self.assertEqual(client.get(f"/api/v1/patients/{self.p.pk}").status_code, 404)
        self.assertEqual(client.get(f"/api/v1/submissions?patient={self.p.pk}").data["results"], [])

    def test_caregiver_sees_only_what_they_sent(self):
        carer = self.user("caregiver")
        link, client = self.link(self.p, carer), self.api(carer)
        own = self.sent(client, day="2026-01-05")
        self.ok(client.get(own))
        self.assertEqual(client.get(self.url).status_code, 404)
        for tail in ("", "/trends", "/notes", "/plans", "/export"):
            self.assertEqual(client.get(f"/api/v1/patients/{self.p.pk}{tail}").status_code, 404)
        self.ok(self.mine.get(own))
        self.assertEqual(self.mine.delete(f"/api/v1/relationships/{link.pk}").status_code, 204)
        self.assertEqual(client.get(own).status_code, 404)
        self.refused(client.post("/api/v1/submissions", {"client_id": str(uuid.uuid4()), "kind": "capd"},
                                 format="json"), 400, "which_patient")

    def test_admin_and_operator_have_no_clinical_access(self):
        for role in ("admin", "operator"):
            self.assertIn(self.api(self.user(role)).get(self.url).status_code, (401, 403, 404))

    def test_closed_patient_account_hides_the_record(self):
        self.link(self.p, self.doc)
        self.ok(self.mine.post("/api/v1/me/close", {"password": PASSWORD}, format="json"), 204)
        self.assert_no_access(self.d)
        self.assertTrue(Submission.objects.filter(patient=self.p).exists())  # kept, not shown

    def test_expired_request_cannot_be_approved(self):
        link = self.link(self.p, self.doc, "pending")
        Relationship.objects.filter(pk=link.pk).update(expires_at=timezone.now())
        self.refused(self.mine.post(f"/api/v1/relationships/{link.pk}/approve", {}, format="json"), 409,
                     "already_decided")
        care.expire_old_requests()
        link.refresh_from_db()
        self.assertEqual(link.status, "expired")

    @override_settings(DOCTOR_MFA_REQUIRED=True)
    def test_mfa_rule_for_doctors(self):
        self.link(self.p, self.doc)
        self.assert_no_access(self.d)
        secret = self.ok(self.d.post("/api/v1/me/mfa"))["secret"]
        self.ok(self.d.post("/api/v1/me/mfa/confirm", {"code": pyotp.TOTP(secret).now()}, format="json"))
        self.ok(self.d.get(self.url))


class Sweep(Base):
    """Every address that can hold patient data, as someone who must not see it."""

    def addresses(self, patient, submission, photo, note):
        p, s = f"/api/v1/patients/{patient.pk}", f"/api/v1/submissions/{submission.pk}"
        return {
            "get": [p, f"{p}/trends", f"{p}/export", f"{p}/notes", f"{p}/plans", s, f"/api/v1/photos/{photo.pk}",
                    f"/api/v1/photos/{photo.pk}?original=1"],
            "post": [f"{s}/read", f"{s}/confirm", f"{s}/answer", f"{s}/review", f"{s}/question", f"{s}/photos",
                     f"{p}/notes", f"{p}/plans"],
            "patch": [f"{s}/values"], "put": [f"/api/v1/notes/{note.pk}"], "delete": [s, f"{s}/values"],
        }

    def test_nobody_gets_in(self):
        patient, author = self.patient(), self.doctor()
        self.link(patient, author)
        client = self.api(patient.user)
        url = f"/api/v1/submissions/{self.start(client)['id']}"
        self.ok(client.post(f"{url}/photos", {"category": "other", "photo": picture()}, format="multipart"), 201)
        submission, photo = Submission.objects.get(), Photo.objects.get()
        self.ok(self.api(author).post(f"/api/v1/patients/{patient.pk}/notes", {"text": "x"}, format="json"), 201)
        revoked, carer = self.doctor(), self.user("caregiver")
        self.link(patient, revoked, "revoked"), self.link(patient, carer, "revoked")
        waiting = self.doctor()
        self.link(patient, waiting, "pending")
        strangers = [None, revoked, waiting, carer, self.doctor(), self.doctor("pending"), self.patient("X").user,
                     self.user("admin"), self.user("operator")]
        body = {"question": "x", "answer": "x", "text": "x", "values": [], "treatment_type": "capd",
                "starts_on": "2026-01-01"}
        for who in strangers:
            client = self.api(who)
            for method, urls in self.addresses(patient, submission, photo, ClinicalNote.objects.get()).items():
                for url in urls:
                    kind = "multipart" if url.endswith("/photos") else "json"
                    data = {"category": "other", "photo": picture("red")} if kind == "multipart" else body
                    if method == "delete":
                        url += "?part=exchange&number=1"
                    if method == "get":
                        response = client.get(url)
                    else:
                        response = getattr(client, method)(url, data, format=kind)
                    with self.subTest(who=who and who.role, method=method, url=url):
                        self.assertIn(response.status_code, (401, 403, 404))
        self.assertEqual(Photo.objects.count(), 1)

    def test_every_patient_address_is_in_the_sweep(self):
        """Fails when an address with a record number is added without an access test."""
        from config.urls import api

        found = set()
        for part in api:
            for pattern in getattr(part, "url_patterns", []):
                route = str(pattern.pattern)
                if "<" in route and route.startswith(("patients", "submissions", "photos", "notes")):
                    found.add(route)
        known = {route.split("?")[0] for urls in self.addresses(*[type("X", (), {"pk": "ID"})] * 4).values()
                 for route in urls}
        found = {"/api/v1/" + r.replace("<int:pk>", "ID").replace("<uuid:pk>", "ID") for r in found}
        self.assertEqual(found, known)


class AuditTrail(Base):
    def test_log_cannot_be_changed(self):
        from django.db import DatabaseError, transaction

        self.user("admin")
        from audit.log import record

        record("test")
        for change in (lambda: AuditLog.objects.update(action="x"), lambda: AuditLog.objects.all().delete()):
            with self.assertRaises(DatabaseError), transaction.atomic():
                change()
        self.assertEqual(AuditLog.objects.get().action, "test")

    def test_opening_a_record_is_logged_without_readings(self):
        p, doc = self.patient(), self.doctor()
        self.link(p, doc)
        url = self.sent(self.api(p.user))
        self.ok(self.api(doc).get(url))
        entry = AuditLog.objects.filter(actor=doc, action="submission_open").get()
        self.assertEqual((entry.patient, entry.outcome), (p, "ok"))
        text = " ".join(str(e.detail) for e in AuditLog.objects.all())
        for secret in ("2300", p.name, p.user.contact):
            self.assertNotIn(secret, text)
