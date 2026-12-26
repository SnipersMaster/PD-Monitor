from datetime import timedelta
from io import StringIO
from unittest.mock import patch

import pyotp
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from accounts.models import ApiSession, DoctorProfile, OneTimeCode, User
from audit.models import SystemEvent
from care.models import Patient
from notifications.models import Delivery, DeviceToken, Notification
from notifications.send import retry_waiting
from notifications.tasks import remind_unread_questions

from .base import PASSWORD, Base, accounts, picture

DETAILS = {"birth_date": "1980-01-01", "treatment_type": "capd"}


class AccountTests(Base):
    def post(self, path, body, client=None):
        with self.captureOnCommitCallbacks(execute=True):
            return (client or self.api()).post(f"/api/v1/account/{path}", body, format="json")

    def register(self, contact="new@example.com", role="patient", **extra):
        body = {"role": role, "contact": contact, "password": PASSWORD, "name": "New Person", **extra}
        if role == "patient":
            body.setdefault("patient", DETAILS)
        return self.post("register", body)

    def code(self):
        return next(word.strip(".") for word in mail.outbox[-1].body.split() if word.strip(".").isdigit())

    def test_register_verify_and_use(self):
        self.ok(self.register(), 202)
        self.refused(self.post("sign-in", {"contact": "new@example.com", "password": PASSWORD}), 403,
                     "contact_not_verified")
        body = {"contact": "NEW@example.com", "password": PASSWORD, "code": self.code()}
        signed = self.ok(self.post("verify", body))
        client = self.api()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {signed['access']}")
        self.assertEqual(self.ok(client.get("/api/v1/me"))["role"], "patient")
        self.assertEqual(self.ok(client.get("/api/v1/me/patient"))["treatment_type"], "capd")
        self.assertEqual(Delivery.objects.exclude(secret="").count(), 0)  # codes are wiped once sent

    def test_registering_a_taken_address_says_nothing(self):
        self.user("patient", "taken@example.com")
        fresh, taken = self.register(), self.register("taken@example.com")
        self.assertEqual((fresh.status_code, fresh.data), (taken.status_code, taken.data))
        self.assertIn("already has", mail.outbox[-1].body)
        self.assertEqual(User.objects.filter(contact="taken@example.com").count(), 1)

    def test_children_cannot_register(self):
        born = timezone.localdate() - timedelta(days=17 * 365)
        response = self.register(patient={**DETAILS, "birth_date": born.isoformat()})
        self.assertEqual(response.status_code, 400)

    def test_nobody_registers_as_admin(self):
        for role in ("admin", "operator"):
            self.assertEqual(self.register(role=role).status_code, 400)

    def test_weak_password(self):
        response = self.post("register", {"role": "caregiver", "contact": "c@example.com", "password": "1234567890",
                                          "name": "C"})
        self.refused(response, 400, "weak_password")

    def test_wrong_codes_run_out(self):
        self.register()
        right = self.code()
        wrong = "000000" if right != "000000" else "111111"
        body = {"contact": "new@example.com", "password": PASSWORD}
        for _i in range(OneTimeCode.MAX_ATTEMPTS):
            self.refused(self.post("verify", {**body, "code": wrong}), 400, "wrong_code")
        self.refused(self.post("verify", {**body, "code": right}), 400, "wrong_code")

    def test_repeated_wrong_passwords_lock_for_a_while(self):
        user = self.user("patient", "p@example.com")
        for _i in range(accounts.FAILURES_ALLOWED):
            self.refused(self.post("sign-in", {"contact": user.contact, "password": "no"}), 401, "wrong_login")
        self.refused(self.post("sign-in", {"contact": user.contact, "password": PASSWORD}), 429, "too_many_tries")
        self.assertTrue(SystemEvent.objects.filter(kind="many_failed_sign_ins").exists())

    def test_refresh_token_works_once(self):
        user = self.user("patient")
        first = self.ok(self.post("sign-in", {"contact": user.contact, "password": PASSWORD}))
        second = self.ok(self.post("refresh", {"refresh": first["refresh"]}))
        self.refused(self.post("refresh", {"refresh": first["refresh"]}), 401, "signed_out")
        self.assertIsNotNone(ApiSession.objects.get().revoked_at)  # someone else holds a copy: all stop
        self.refused(self.post("refresh", {"refresh": second["refresh"]}), 401, "signed_out")

    def test_access_token_expires(self):
        client = self.api(self.user("patient"))
        self.ok(client.get("/api/v1/me"))
        ApiSession.objects.update(access_expires_at=timezone.now())
        self.assertEqual(client.get("/api/v1/me").status_code, 401)

    def test_password_reset_ends_sessions(self):
        user = self.user("patient")
        client = self.api(user)
        self.ok(self.post("request-reset", {"contact": user.contact}), 202)
        body = {"contact": user.contact, "code": self.code(), "password": "another long one 2"}
        self.ok(self.post("reset", body), 204)
        self.assertEqual(client.get("/api/v1/me").status_code, 401)
        self.ok(self.post("sign-in", {"contact": user.contact, "password": "another long one 2"}))
        count = len(mail.outbox)
        self.ok(self.post("request-reset", {"contact": "nobody@example.com"}), 202)
        self.assertEqual(len(mail.outbox), count)

    def test_contact_change(self):
        user = self.user("patient")
        old, client = user.contact, self.api(user)
        with self.captureOnCommitCallbacks(execute=True):
            self.ok(client.post("/api/v1/me/contact", {"contact": "b@example.com", "password": PASSWORD},
                                format="json"), 202)
        code = self.code()
        wrong = "000000" if code != "000000" else "111111"
        self.refused(client.post("/api/v1/me/contact/confirm", {"code": wrong}, format="json"), 400, "wrong_code")
        self.assertEqual(OneTimeCode.objects.get().attempts, 1)
        with self.captureOnCommitCallbacks(execute=True):
            response = client.post("/api/v1/me/contact/confirm", {"code": code}, format="json")
        self.assertLess(response.status_code, 300)
        user.refresh_from_db()
        self.assertEqual(user.contact, "b@example.com")
        self.assertEqual(mail.outbox[-1].to, [old])

    def test_two_step_sign_in(self):
        user = self.user("doctor")
        DoctorProfile.objects.create(user=user, legal_name="D", registration_number="1", specialty="N")
        client = self.api(user)
        secret = self.ok(client.post("/api/v1/me/mfa"))["secret"]
        codes = self.ok(client.post("/api/v1/me/mfa/confirm", {"code": pyotp.TOTP(secret).now()}, format="json"))
        body = {"contact": user.contact, "password": PASSWORD}
        self.refused(self.post("sign-in", body), 401, "otp_required")
        self.refused(self.post("sign-in", {**body, "otp": pyotp.TOTP(secret).now()}), 401, "wrong_otp")  # used
        recovery = codes["recovery_codes"][0]
        self.ok(self.post("sign-in", {**body, "otp": recovery}))
        self.refused(self.post("sign-in", {**body, "otp": recovery}), 401, "wrong_otp")
        user.refresh_from_db()
        self.assertNotIn(secret, user.mfa_secret)

    def test_register_again_after_closing(self):
        user = self.user("patient", "p@example.com")
        Patient.objects.create(user=user, name="P", birth_date="1980-01-01", treatment_type="apd")
        accounts.close_account(user, PASSWORD)
        self.ok(self.register("p@example.com"), 202)
        self.assertEqual(User.objects.filter(contact="p@example.com").count(), 2)

    def test_create_admin(self):
        with patch("getpass.getpass", return_value=PASSWORD):
            call_command("create_admin", "a@example.com", "Admin", stdout=StringIO())
        self.assertEqual(User.objects.get().role, "admin")


class DoctorVerificationTests(Base):
    def test_documents_then_decision(self):
        doc, admin = self.doctor("incomplete", license_expires_on=None), self.user("admin")
        with self.assertRaisesMessage(Exception, "not sent any documents"):
            accounts.decide_doctor(doc.doctor, admin, "verified", "ok", "register", timezone.localdate())
        client = self.api(doc)
        self.ok(client.post("/api/v1/me/doctor/documents", {"kind": "license", "file": picture()},
                            format="multipart"), 201)
        doc.doctor.refresh_from_db()
        self.assertEqual(doc.doctor.verification, "pending")
        with self.assertRaisesMessage(Exception, "license expiry date"):
            accounts.decide_doctor(doc.doctor, admin, "verified", "ok")
        accounts.decide_doctor(doc.doctor, admin, "verified", "ok", "Ministry register",
                               timezone.localdate() + timedelta(days=30))
        self.assertTrue(Notification.objects.filter(user=doc, kind="verification_decided").exists())
        self.assertEqual(self.ok(client.get("/api/v1/me/doctor"))["verification"], "verified")

    def test_changing_details_flags_but_keeps_access(self):
        doc, patient = self.doctor(), self.patient()
        self.link(patient, doc)
        client = self.api(doc)
        self.ok(client.patch("/api/v1/me/doctor", {"registration_number": "T-9"}, format="json"))
        doc.doctor.refresh_from_db()
        self.assertTrue(doc.doctor.changed_since_verified)
        self.ok(client.get(f"/api/v1/patients/{patient.pk}"))

    def test_bad_document(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        response = self.api(self.doctor()).post(
            "/api/v1/me/doctor/documents", {"kind": "license", "file": SimpleUploadedFile("a.pdf", b"<html>")},
            format="multipart")
        self.refused(response, 400, "bad_file")


class NotificationTests(Base):
    def test_push_needs_agreement_and_holds_no_health_information(self):
        from care import services as care

        for agreed in (False, True):
            patient, doc = self.patient(), self.doctor()
            patient.user.outside_messages = agreed
            patient.user.save()
            DeviceToken.objects.create(user=patient.user, token=f"t{agreed}")
            sent = []
            with patch("notifications.providers.LogPush.send", lambda _self, *a: sent.append(a)):
                with self.captureOnCommitCallbacks(execute=True):
                    care.use_invitation(doc, care.invite(patient, "doctor")[1])
            self.assertEqual(len(sent), int(agreed))
            self.assertTrue(Notification.objects.filter(user=patient.user, kind="access_requested").exists())
            self.assertNotIn(patient.name, str(sent))

    def test_failed_message_is_tried_again_then_reported(self):
        user = self.user("patient")
        with patch("notifications.providers.Email.send", side_effect=OSError):
            with self.captureOnCommitCallbacks(execute=True):
                accounts.request_password_reset(user.contact)
            for _i in range(6):
                Delivery.objects.update(next_try_at=timezone.now())
                retry_waiting()
        delivery = Delivery.objects.get()
        self.assertEqual((delivery.status, delivery.attempts, delivery.secret), ("failed", Delivery.MAX_ATTEMPTS, ""))
        self.assertTrue(SystemEvent.objects.filter(kind="delivery_failed").exists())

    def test_one_reminder_for_an_unread_question(self):
        user = self.user("patient", outside_messages=True)
        note = Notification.objects.create(user=user, kind="question_asked")
        Notification.objects.filter(pk=note.pk).update(at=timezone.now() - timedelta(days=2))
        for _i in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                remind_unread_questions()
        self.assertEqual(len(mail.outbox), 1)

    def test_list_and_read_in_arabic(self):
        user = self.user("patient", language="ar")
        note = Notification.objects.create(user=user, kind="question_asked")
        client = self.api(user)
        self.ok(client.get("/api/v1/notifications?unread=1"))
        self.ok(client.post("/api/v1/notifications/read", {"ids": [note.pk]}, format="json"), 204)
        self.assertEqual(client.get("/api/v1/notifications?unread=1").data["results"], [])
