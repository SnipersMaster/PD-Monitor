import io
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from PIL import Image

from care.models import Patient
from notifications.models import Notification
from records.models import FieldDefinition, Observation, Photo, RetentionPolicy, Submission

from .base import YESTERDAY, Base, picture, reader

ROWS = [("capd_date", 0, "2026-12-01", .99), ("capd_fill_volume", 1, "2,000", .99),
        ("capd_drain_volume", 1, "2300", .60), ("capd_fill_volume", 2, "2O00", .99),
        ("capd_drain_volume", 2, "1950", .99)]


def value_of(data, key, number=0):
    return next(o for o in data["observations"] if (o["key"], o["number"]) == (key, number))


class SubmissionTests(Base):
    def setUp(self):
        super().setUp()
        self.p, self.doc = self.patient(), self.doctor()
        self.link(self.p, self.doc)
        self.c, self.d = self.api(self.p.user), self.api(self.doc)

    def patch(self, url, *items, client=None):
        return (client or self.c).patch(f"{url}/values", {"values": list(items)}, format="json")

    def confirm(self, url, seen=False, client=None):
        return (client or self.c).post(f"{url}/confirm", {"warnings_seen": seen}, format="json")

    def test_typed_day(self):
        url = self.typed(self.c)
        data = self.ok(self.confirm(url))
        self.assertEqual((data["status"], data["uf_ml"], data["date"]), ("submitted", 250, YESTERDAY()))
        self.assertTrue(all(o["status"] == "confirmed" for o in data["observations"]))
        self.assertTrue(Notification.objects.filter(user=self.doc, kind="submission_sent").exists())

    def test_starting_twice_gives_the_same_submission(self):
        body = {"client_id": str(uuid.uuid4()), "kind": "capd"}
        first = self.ok(self.c.post("/api/v1/submissions", body, format="json"), 201)
        self.assertEqual(self.ok(self.c.post("/api/v1/submissions", body, format="json"))["id"], first["id"])
        self.refused(self.c.post("/api/v1/submissions", {**body, "kind": "apd"}, format="json"), 409, "client_id_used")

    def test_photo_values_need_checking(self):
        url = self.with_photo(self.c, ROWS)
        data = self.ok(self.c.get(url))
        self.assertEqual(data["status"], "awaiting_confirmation")
        self.assertEqual(value_of(data, "capd_fill_volume", 1)["value"], "2000")
        self.assertEqual(value_of(data, "capd_drain_volume", 1)["flag"], "unsure")
        unreadable = value_of(data, "capd_fill_volume", 2)
        self.assertEqual((unreadable["flag"], unreadable["value"], unreadable["raw_value"]), ("unreadable", "", "2O00"))
        missing = self.refused(self.confirm(url), 400, "not_complete")["missing"]
        self.assertEqual({(m["key"], m["number"]) for m in missing},
                         {("capd_drain_volume", 1), ("capd_fill_volume", 2)})
        # Nothing is confirmed by itself, and doctors see it as unconfirmed.
        self.assertFalse(Observation.objects.exclude(status="unconfirmed").exists())
        self.assertIsNone(self.ok(self.d.get(url))["confirmed_at"])
        self.ok(self.patch(url, {"key": "capd_drain_volume", "number": 1, "checked": True},
                           {"key": "capd_fill_volume", "number": 2, "value": "2000"}))
        data = self.ok(self.confirm(url))
        fixed = value_of(data, "capd_fill_volume", 2)
        self.assertEqual((fixed["status"], fixed["raw_value"], fixed["corrections"][0]["new"]),
                         ("corrected", "2O00", "2000"))
        self.assertEqual(value_of(data, "capd_drain_volume", 1)["status"], "confirmed")
        self.assertEqual(data["uf_ml"], 250)

    def test_photo_that_cannot_be_read_becomes_a_form(self):
        url = f"/api/v1/submissions/{self.start(self.c)['id']}"
        self.ok(self.c.post(f"{url}/photos", {"category": "capd_log", "photo": picture()}, format="multipart"), 201)
        with reader(side_effect=RuntimeError), self.captureOnCommitCallbacks(execute=True):
            self.ok(self.c.post(f"{url}/read"))
        data = self.ok(self.c.get(url))
        self.assertEqual((data["status"], data["photos"][0]["reading"]), ("awaiting_confirmation", "failed"))

    def test_i_do_not_know_is_accepted_and_uf_is_unknown(self):
        url = self.typed(self.c, values=[self.CAPD[0], {"key": "capd_drain_volume", "number": 1, "value": "",
                                                         "checked": True}])
        self.assertIsNone(self.ok(self.confirm(url))["uf_ml"])

    def test_bad_values(self):
        url = self.typed(self.c)
        response = self.patch(url, {"key": "capd_fill_volume", "number": 1, "value": "-5"},
                              {"key": "apd_cycles", "value": "5"}, {"key": "capd_fill_volume", "value": "5"},
                              {"key": "capd_drain_volume", "number": 2, "value": "2100"})
        self.assertEqual(set(self.refused(response, 400, "bad_values")["fields"]),
                         {"capd_fill_volume:1", "apd_cycles", "capd_fill_volume"})
        self.assertEqual(value_of(self.ok(self.c.get(url)), "capd_drain_volume", 2)["value"], "1950")  # all or nothing

    def test_warnings_ask_but_do_not_block(self):
        FieldDefinition.objects.filter(key="body_weight").update(high=200)
        url = self.typed(self.c, values=[*self.CAPD, {"key": "capd_uf", "number": 1, "value": "500"},
                                         {"key": "body_weight", "value": "650"}])
        warnings = self.refused(self.confirm(url), 409, "look_again")["warnings"]
        self.assertEqual({w["code"] for w in warnings}, {"uf_mismatch", "out_of_range"})
        self.assertEqual(self.ok(self.confirm(url, seen=True))["uf_ml"], 250)

    def test_same_day_twice_warns(self):
        self.sent(self.c)
        warnings = self.refused(self.confirm(self.typed(self.c)), 409, "look_again")["warnings"]
        self.assertEqual([w["code"] for w in warnings], ["same_day_already_sent"])

    def test_future_date_is_refused(self):
        url = self.typed(self.c, day=(timezone.localdate() + timedelta(days=2)).isoformat())
        self.assertEqual(self.refused(self.confirm(url, True), 400, "not_complete")["missing"][0]["reason"],
                         "in_the_future")

    def test_arabic_digits(self):
        url = self.typed(self.c, values=[{"key": "capd_fill_volume", "number": 1, "value": "٢٠٠٠"},
                                         {"key": "capd_drain_volume", "number": 1, "value": "٢٢٥٠"}])
        self.assertEqual(self.ok(self.confirm(url))["uf_ml"], 250)

    def test_apd_and_times(self):
        url = self.typed(self.c, "apd", [{"key": "apd_uf_total", "value": "-120"}, {"key": "apd_start", "value": "22:00"},
                                         {"key": "apd_end", "value": "06:30"}, {"key": "apd_duration", "value": "8:30"}],
                         day="2026-12-01")
        data = self.ok(self.confirm(url))
        self.assertEqual(data["uf_ml"], -120)
        o = Observation.objects.get(field__key="apd_uf_total")
        self.assertEqual(timezone.localtime(o.observed_at).strftime("%d %H:%M"), "02 06:30")
        self.assertEqual(value_of(data, "apd_duration")["value"], "510")

    def test_review_question_answer(self):
        url = self.sent(self.c)
        self.assertEqual(self.c.post(f"{url}/review").status_code, 403)
        self.ok(self.d.post(f"{url}/question", {"question": "Is the drain right?"}, format="json"))
        self.refused(self.d.post(f"{url}/review"), 409, "question_open")
        self.ok(self.patch(url, {"key": "capd_drain_volume", "number": 2, "value": "2050"}))
        self.refused(self.c.post(f"{url}/answer", {"answer": "Typing mistake"}, format="json"), 409, "not_confirmed")
        self.assertEqual(self.ok(self.confirm(url, True))["uf_ml"], 350)
        data = self.ok(self.c.post(f"{url}/answer", {"answer": "Typing mistake"}, format="json"))
        self.assertEqual(data["status"], "submitted")
        self.assertEqual(value_of(data, "capd_drain_volume", 2)["corrections"][0]["old"], "1950")
        self.assertEqual(self.ok(self.d.post(f"{url}/review"))["status"], "reviewed")
        self.refused(self.patch(url, {"key": "capd_drain_volume", "number": 2, "value": "1"}), 409, "not_open")
        kinds = set(Notification.objects.values_list("kind", flat=True))
        self.assertLessEqual({"question_asked", "question_answered", "submission_reviewed"}, kinds)

    def test_drafts_cannot_be_reviewed(self):
        url = self.typed(self.c)
        self.refused(self.d.post(f"{url}/review"), 409, "not_sent")
        self.assertEqual(self.d.delete(url).status_code, 404)

    def test_discard_only_before_sending(self):
        url = self.with_photo(self.c, ROWS)
        files = [Photo.objects.get().file.name, Photo.objects.get().view.name]
        with self.captureOnCommitCallbacks(execute=True):
            self.ok(self.c.delete(url), 204)
        self.assertFalse(any((Path(settings.MEDIA_ROOT) / f).exists() for f in files))
        self.refused(self.c.delete(self.sent(self.c)), 409, "already_sent")

    def test_remove_a_misread_line(self):
        url = self.with_photo(self.c, ROWS)
        data = self.ok(self.c.delete(f"{url}/values?part=exchange&number=2"))
        self.assertFalse([o for o in data["observations"] if o["number"] == 2])

    def test_caregiver_confirms_only_with_leave(self):
        carer = self.user("caregiver")
        self.link(self.p, carer, may_confirm=False)
        client = self.api(carer)
        url = self.typed(client)
        self.refused(self.confirm(url, client=client), 403, "patient_must_confirm")
        data = self.ok(self.confirm(url))
        self.assertEqual((data["sent_by"]["role"], data["confirmed_by"]["role"]), ("caregiver", "patient"))

    def test_notes(self):
        base = f"/api/v1/patients/{self.p.pk}/notes"
        note = self.ok(self.d.post(base, {"text": "Private"}, format="json"), 201)
        self.assertEqual(self.ok(self.c.get(base)), [])
        self.ok(self.d.put(f"/api/v1/notes/{note['id']}", {"text": "Better", "shared_with_patient": True}, format="json"))
        seen = self.ok(self.c.get(base))[0]["versions"]
        self.assertEqual([v["text"] for v in seen], ["Better", "Private"])
        colleague = self.doctor()
        self.link(self.p, colleague)
        self.refused(self.api(colleague).put(f"/api/v1/notes/{note['id']}", {"text": "x"}, format="json"), 403, "not_yours")

    def test_plans_and_profile_changes(self):
        base = f"/api/v1/patients/{self.p.pk}"
        self.ok(self.d.post(f"{base}/plans", {"treatment_type": "apd", "text": "5 cycles", "starts_on": "2026-12-01"},
                            format="json"), 201)
        self.assertEqual(self.ok(self.c.get(f"{base}/plans"))[0]["text"], "5 cycles")
        self.ok(self.c.patch("/api/v1/me/patient", {"cycler_model": "Example 1"}, format="json"))
        self.assertEqual(self.ok(self.d.get(base))["changes"][0]["new"], "Example 1")


class PhotoTests(Base):
    def setUp(self):
        super().setUp()
        self.p = self.patient()
        self.c = self.api(self.p.user)
        self.url = f"/api/v1/submissions/{self.start(self.c)['id']}"

    def upload(self, photo, **fields):
        return self.c.post(f"{self.url}/photos", {"category": "capd_log", "photo": photo, **fields}, format="multipart")

    def test_original_is_kept_and_the_view_is_clean(self):
        exif = Image.Exif()
        exif[0x010F], exif[0x0112] = "SecretCamera", 6
        original = picture(size=(80, 60), kind="JPEG", exif=exif)
        content = original.read()
        original.seek(0)
        photo = self.ok(self.upload(original), 201)
        same = self.c.get(f"/api/v1/photos/{photo['id']}?original=1")
        self.assertEqual(b"".join(same.streaming_content), content)
        clean = self.c.get(f"/api/v1/photos/{photo['id']}")
        self.assertIn("no-store", clean["Cache-Control"])
        body = b"".join(clean.streaming_content)
        self.assertNotIn(b"SecretCamera", body)
        self.assertEqual(Image.open(io.BytesIO(body)).size, (60, 80))  # turned upright

    def test_same_photo_twice(self):
        self.ok(self.upload(picture()), 201)
        self.ok(self.upload(picture()), 200)
        self.assertEqual(Photo.objects.count(), 1)

    def test_not_a_picture(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        for content in (b"", b"<script>", b"\x89PNG broken"):
            response = self.upload(SimpleUploadedFile("a.png", content))
            self.assertEqual(response.status_code, 400)
        with override_settings(MAX_UPLOAD_BYTES=10):
            self.refused(self.upload(picture()), 400, "file_too_large")

    def test_photo_sent_in_two_submissions_warns(self):
        self.ok(self.upload(picture("blue")), 201)
        Submission.objects.update(status="submitted", confirmed_at=timezone.now())
        second = f"/api/v1/submissions/{self.start(self.c)['id']}"
        self.ok(self.c.post(f"{second}/photos", {"category": "other", "photo": picture("blue")}, format="multipart"), 201)
        self.ok(self.c.post(f"{second}/read"))
        codes = [w["code"] for w in self.ok(self.c.get(second))["problems"]["warnings"]]
        self.assertIn("photo_already_sent", codes)


class RetentionTests(Base):
    def test_nothing_goes_without_an_approved_period(self):
        patient = self.patient()
        client = self.api(patient.user)
        url = f"/api/v1/submissions/{self.start(client)['id']}"
        photo = self.ok(client.post(f"{url}/photos", {"category": "other", "photo": picture()}, format="multipart"), 201)
        Submission.objects.update(status="submitted", confirmed_at=timezone.now() - timedelta(days=4000))

        def run(*args):
            with self.captureOnCommitCallbacks(execute=True):
                call_command("apply_retention", *args, stdout=io.StringIO())
            return Photo.objects.get().deleted_at

        self.assertIsNone(run("--delete"))
        RetentionPolicy.objects.filter(data="photos").update(days=3650)
        self.assertIsNone(run())  # only shows what it would do
        Patient.objects.update(legal_hold=True)
        self.assertIsNone(run("--delete"))
        Patient.objects.update(legal_hold=False)
        self.assertIsNotNone(run("--delete"))
        self.assertEqual(client.get(f"/api/v1/photos/{photo['id']}").status_code, 404)
