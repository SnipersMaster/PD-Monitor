"""The web pages: who gets in, and that each page and form works in both languages."""

from datetime import timedelta

import pyotp
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from accounts.models import DoctorProfile, User
from audit.models import AuditLog
from reading.models import ExtractionProfile
from records.models import ClinicalNote, FieldDefinition, Photo, RetentionPolicy, Submission

from .base import PASSWORD, Base, picture


class WebBase(Base):
    def setUp(self):
        super().setUp()
        self.p, self.doc = self.patient("Test Patient"), self.doctor()
        self.link(self.p, self.doc, decided_at=timezone.now())
        self.api_client = self.api(self.p.user)
        self.url = self.sent(self.api_client)
        self.s = Submission.objects.get()

    def staff(self, role="admin"):
        user = self.user(role, mfa_enabled=True)
        return user

    def enter(self, user):
        self.client.force_login(user, backend="accounts.auth.ContactBackend")

    def page(self, name, *args, status=200, query="", **post):
        url = reverse(name, args=args) + query
        response = self.client.post(url, post) if post else self.client.get(url)
        self.assertEqual(response.status_code, status, url)
        return response


class SignInTests(WebBase):
    def test_sign_in_and_out(self):
        self.assertRedirects(self.client.get(reverse("doctor:patients")), "/sign-in?next=/doctor/")
        self.assertContains(self.page("sign-in", contact=self.doc.contact, password="x"), "Wrong contact or password")
        response = self.page("sign-in", contact=self.doc.contact, password=PASSWORD, next="https://evil.example/", status=302)
        self.assertEqual(response.url, "/")
        self.page("doctor:patients")
        self.page("sign-out", status=302, x="1")
        self.page("doctor:patients", status=302)

    def test_register_verify_and_send_license(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.page("register", status=302, contact="new@example.com", password=PASSWORD, legal_name="Dr New",
                      registration_number="N1", specialty="Nephrology", organizations="A\nB")
        code = next(w.strip(".") for w in mail.outbox[-1].body.split() if w.strip(".").isdigit())
        self.assertContains(self.page("verify", contact="new@example.com", password=PASSWORD, code="1"), "wrong")
        self.page("verify", contact="new@example.com", password=PASSWORD, code=code, status=302)
        self.assertRedirects(self.client.get("/"), reverse("doctor:verification"))
        self.client.post(reverse("doctor:verification"), {"do": "document", "kind": "license", "file": picture()})
        self.assertEqual(DoctorProfile.objects.get(legal_name="Dr New").verification, "pending")

    def test_admin_must_set_up_two_steps(self):
        admin = self.user("admin")
        self.page("sign-in", contact=admin.contact, password=PASSWORD, status=302)
        self.assertRedirects(self.client.get(reverse("console:overview")), reverse("mfa"))
        self.page("mfa")
        admin.refresh_from_db()
        secret = admin.get_mfa_secret()
        self.assertContains(self.page("mfa", code="1"), secret)  # still the same key after a wrong code
        self.assertContains(self.page("mfa", code=pyotp.TOTP(secret).now()), "Recovery codes")
        self.page("console:overview")
        self.page("sign-out", status=302, x="1")
        asked = self.page("sign-in", contact=admin.contact, password=PASSWORD)
        self.assertContains(asked, 'name="otp"')
        User.objects.update(mfa_last_step=0)
        self.page("sign-in", contact=admin.contact, password=PASSWORD, otp=pyotp.TOTP(secret).now(), status=302)
        self.page("console:overview")

    def test_suspension_ends_a_web_session(self):
        from accounts import services

        self.enter(self.doc)
        self.page("doctor:patients")
        services.suspend(self.doc, self.staff(), "test")
        self.page("doctor:patients", status=302)
        services.reactivate(self.doc, self.staff(), "test")
        self.page("doctor:patients", status=302)

    def test_account_page(self):
        self.enter(self.doc)
        self.page("account")
        self.page("account", do="password", old=PASSWORD, new="a different one 3", status=302)
        self.page("account", do="preferences", language="ar", status=302)
        self.assertContains(self.page("account"), 'dir="rtl"')
        self.page("account", do="close", password="a different one 3", status=302)
        self.page("account", status=302)

    def test_too_many_posts(self):
        for _i in range(30):
            self.client.post(reverse("forgot"), {"contact": "a@example.com"})
        self.assertEqual(self.client.post(reverse("forgot"), {"contact": "a@example.com"}).status_code, 429)


class DoctorPages(WebBase):
    def pages(self):
        note = ClinicalNote.objects.first()
        photo = Photo.objects.first()
        return [("doctor:patients",), ("doctor:ask",), ("doctor:patient", self.p.pk), ("doctor:trends",),
                ("doctor:patient-trends", self.p.pk), ("doctor:export", self.p.pk), ("doctor:review",),
                ("doctor:submission", self.s.pk), ("doctor:verification",), ("doctor:notifications",),
                *([("doctor:photo", photo.pk)] if photo else []), *([("doctor:note", note.pk)] if note else [])]

    def test_every_page_in_both_languages(self):
        self.with_photo(self.api_client, [("capd_date", 0, "2026-12-01", .99), ("capd_fill_volume", 1, "2O", .4)])
        draft = Submission.objects.exclude(pk=self.s.pk).get()
        self.enter(self.doc)
        for language in ("en", "ar"):
            self.client.cookies["django_language"] = language
            for name, *args in self.pages():
                if name != "doctor:note":
                    self.page(name, *args)
            self.assertContains(self.page("doctor:submission", draft.pk), "2O")
        self.client.cookies["django_language"] = "en"
        self.assertContains(self.page("doctor:submission", draft.pk), "has not confirmed these values")

    def test_strangers_get_nothing(self):
        self.with_photo(self.api_client, [])
        self.enter(self.doc)
        self.page("doctor:patient", self.p.pk, do="note", text="Secret words", status=302)
        private = [p for p in self.pages() if len(p) > 1]
        self.assertEqual(len(private), 6)
        for user in (self.doctor(), self.doctor("pending"), self.patient("X").user, self.staff(), self.staff("operator")):
            self.enter(user)
            for name, *args in private:
                for method in ("get", "post"):
                    response = getattr(self.client, method)(reverse(name, args=args))
                    with self.subTest(role=user.role, name=name, method=method):
                        self.assertIn(response.status_code, (302, 404, 405))
        for name in ("doctor:patients", "doctor:review", "doctor:trends"):
            self.enter(self.doctor())
            self.assertNotContains(self.page(name), "Test Patient")

    def test_why_a_doctor_sees_nothing(self):
        self.enter(self.doc)
        self.assertNotContains(self.page("doctor:patients"), "once an administrator has verified you")
        self.enter(self.doctor("pending"))
        self.assertContains(self.page("doctor:patients"), "once an administrator has verified you")
        self.enter(self.doctor(license_expires_on=timezone.localdate() - timedelta(days=1)))
        self.assertContains(self.page("doctor:patients"), "license date has passed")

    def test_review_question_note_plan(self):
        self.enter(self.doc)
        self.assertContains(self.page("doctor:review"), "Test Patient")
        self.page("doctor:submission", self.s.pk, do="question", question="Sure?", status=302)
        self.s.refresh_from_db()
        self.assertEqual(self.s.status, "clarification")
        self.ok(self.api_client.post(f"{self.url}/answer", {"answer": "Yes, sure"}, format="json"))
        self.assertContains(self.page("doctor:submission", self.s.pk), "Yes, sure")
        self.page("doctor:submission", self.s.pk, do="review", status=302)
        self.page("doctor:submission", self.s.pk, do="note", text="First", status=302)
        self.page("doctor:note", ClinicalNote.objects.get().pk, text="Second", shared="on", status=302)
        page = self.page("doctor:submission", self.s.pk)
        self.assertContains(page, "First")
        self.assertContains(page, "Second")
        self.page("doctor:patient", self.p.pk, do="plan", treatment_type="capd", text="Plan A", starts_on="2026-12-01",
                  status=302)
        self.assertContains(self.page("doctor:patient", self.p.pk), "Plan A")

    def test_ask_for_access_and_leave(self):
        from care import services as care

        other = self.patient("Other Person")
        self.enter(self.doc)
        self.assertContains(self.page("doctor:ask", code="AAAAA", organization="Test Clinic"), "wrong, used or too old")
        self.page("doctor:ask", code=care.invite(other, "doctor")[1], organization="Test Clinic", status=302)
        page = self.page("doctor:patients")
        self.assertContains(page, "Waiting for the patient")
        self.assertNotContains(page, "Other Person")
        link = self.doc.relationships.get(patient=self.p)
        self.page("doctor:leave", link.pk, x="1", status=302)
        self.page("doctor:patient", self.p.pk, status=404)

    def test_text_from_patients_is_escaped(self):
        Submission.objects.update(comment="<script>alert(1)</script>")
        self.enter(self.doc)
        self.assertNotContains(self.page("doctor:submission", self.s.pk), "<script>alert")

    def test_odd_dates(self):
        self.enter(self.doc)
        for query in ("?period=own&since=x", "?period=own", "?period=all", "?period=zzz", "?period=own&until=2020-01-01"):
            self.page("doctor:patient-trends", self.p.pk, query=query)


class ConsolePages(WebBase):
    def test_every_page_and_who_may_open_it(self):
        self.doc.doctor.documents.create(kind="license", file=picture(), content_type="image/png")
        document = self.doc.doctor.documents.get()
        both = [("console:overview",), ("console:events",), ("console:reading",)]
        admin = [("console:doctors",), ("console:doctor", self.doc.doctor.pk), ("console:document", document.pk),
                 ("console:accounts",), ("console:account", self.p.user_id), ("console:audit",), ("console:settings",),
                 ("console:field", FieldDefinition.objects.first().pk), ("console:profile", ExtractionProfile.objects.first().pk)]
        self.enter(self.staff())
        for language in ("en", "ar"):
            self.client.cookies["django_language"] = language
            for name, *args in both + admin:
                self.page(name, *args)
        self.enter(self.staff("operator"))
        for name, *args in both:
            self.page(name, *args)
        for user in (self.staff("operator"), self.doc, self.p.user):
            self.enter(user)
            for name, *args in admin + ([] if user.role == "operator" else both):
                self.page(name, *args, status=302)

    def test_no_reading_or_patient_text_in_the_console(self):
        self.enter(self.staff())
        for name in ("overview", "events", "audit", "reading", "settings"):
            self.assertNotContains(self.page(f"console:{name}"), "Test Patient")

    def test_verify_a_doctor(self):
        doc = self.doctor("pending", license_expires_on=None)
        self.enter(self.staff())
        self.assertContains(self.page("console:doctors"), doc.doctor.legal_name)
        pk = doc.doctor.pk
        self.assertContains(self.page("console:doctor", pk, decision="verified", reason="ok"), "license expiry date")
        until = (timezone.localdate() + timedelta(days=9)).isoformat()
        self.page("console:doctor", pk, decision="verified", reason="ok", source="Register", license_expires_on=until,
                  status=302)
        doc.doctor.refresh_from_db()
        self.assertEqual(doc.doctor.verification, "verified")

    def test_account_actions(self):
        self.enter(self.staff())
        pk = self.doc.pk
        self.assertContains(self.page("console:account", pk, do="suspend"), "required")
        self.page("console:account", pk, do="suspend", reason="test", status=302)
        self.assertEqual(User.objects.get(pk=pk).status, "suspended")
        self.page("console:account", pk, do="reactivate", reason="test", status=302)
        self.page("console:account", pk, do="sessions", reason="test", status=302)
        User.objects.filter(pk=pk).update(mfa_enabled=True)
        self.page("console:account", pk, do="mfa", reason="test", status=302)
        self.assertFalse(User.objects.get(pk=pk).mfa_enabled)

    def test_audit_search_and_export(self):
        self.enter(self.staff())
        self.assertContains(self.page("console:audit", query="?action=submission_confirm"), "submission_confirm")
        response = self.page("console:audit", query=f"?patient={self.p.pk}&export=1")
        text = b"".join(response.streaming_content).decode()
        self.assertIn("submission_confirm", text)
        self.assertTrue(AuditLog.objects.filter(action="audit_export").exists())

    def test_settings(self):
        self.enter(self.staff())
        weight = FieldDefinition.objects.get(key="body_weight")
        form = {"label_en": "Weight", "label_ar": "الوزن", "active": "on"}
        self.assertContains(self.page("console:field", weight.pk, **form, low="90", high="20"), "below the upper")
        self.page("console:field", weight.pk, **form, low="20", high="250", status=302)
        policy = RetentionPolicy.objects.get(data="photos")
        self.page("console:retention", policy.pk, **{"photos-days": "3650"}, status=302)
        policy.refresh_from_db()
        self.assertEqual(policy.days, 3650)

    def test_profile_versions(self):
        self.enter(self.staff())
        old = ExtractionProfile.objects.get(category="weight")
        for layout in ("{", '{"x": 1}', '{"largest": "nope"}', '{"patterns": {"body_weight": ["(" ]}}'):
            self.page("console:profile", old.pk, min_confidence="0.9", layout=layout)
        self.page("console:profile", old.pk, min_confidence="0.9", layout='{"largest": "body_weight"}', status=302)
        new = ExtractionProfile.objects.get(category="weight", active=True)
        self.assertEqual((new.version, ExtractionProfile.objects.filter(category="weight").count()), (2, 2))
