import io
import tempfile
import uuid
from pathlib import Path

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from . import readings
from .models import CareLink, Reading, Record, User

PASSWORD = "quiet-harbour-71"


def field(key, value, raw="same", state="clear", group=None, **extra):
    return {"key": key, "value": value, "raw": value if raw == "same" else raw, "state": state, "group": group, **extra}


def exchange(group, fill, drain, uf):
    return [
        field("fill_volume", fill, group=group),
        field("drain_volume", drain, group=group),
        field("uf", uf, group=group),
    ]


def capd(date="2026-12-20", **extra):
    items = [field("date", date), *exchange(0, "2000", "2150", "150"), *exchange(1, "2000", "2100", "130")]
    return {"kind": "capd", "how": "live", "readings": items, **extra}


def vitals(date="2026-12-20", **extra):
    items = [field("date", date), field("sys", "134"), field("dia", "82"), field("weight", "71.8")]
    return {"kind": "vitals", "how": "live", "readings": items, **extra}


def picture(format_="JPEG"):
    data = io.BytesIO()
    Image.new("RGB", (20, 10), "white").save(data, format_)
    return SimpleUploadedFile("log.jpg", data.getvalue(), content_type="image/jpeg")


class ReadingsTest(SimpleTestCase):
    def test_normalise(self):
        for type_, text, expected in [
            ("number", "٢٠٠٠", "2000"),
            ("number", "2,150 mL", "2150"),
            ("number", "1.360", "1.36"),
            ("number", "٧١٫٨ kg", "71.8"),
            ("number", "0.0", "0"),
            ("signed", "−150", "-150"),
            ("signed", "+150", "150"),
            ("time", "7:05", "07:05"),
            ("date", "٢٠٢٦-١٢-٢٠", "2026-12-20"),
            ("text", "  None ", "None"),
            ("look", "cloudy", "cloudy"),
            ("number", "", ""),
        ]:
            with self.subTest(text=text):
                self.assertEqual(readings.normalise(type_, text), expected)

    def test_normalise_refuses(self):
        for type_, text in [
            ("number", "-5"), ("number", "12O"), ("number", "1e5"), ("number", "nan"), ("time", "24:00"),
            ("date", "2026-02-30"), ("date", "20/12/2026"), ("look", "pink"), ("text", "x" * 201),
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                readings.normalise(type_, text)

    def test_ultrafiltration(self):
        full = {(0, "fill_volume"): "2000", (0, "drain_volume"): "2150", (0, "uf"): "999"}
        self.assertEqual(readings.ultrafiltration("capd", full), 150)
        self.assertEqual(readings.ultrafiltration("capd", {**full, (1, "uf"): "-50"}), 100)
        self.assertIsNone(readings.ultrafiltration("capd", {**full, (1, "fill_volume"): "2000"}))
        self.assertIsNone(readings.ultrafiltration("capd", {}))
        self.assertEqual(readings.ultrafiltration("apd", {(None, "uf_total"): "742"}), 742)
        self.assertEqual(readings.ultrafiltration("apd", {(None, "uf_total"): "0"}), 0)
        self.assertIsNone(readings.ultrafiltration("vitals", {(None, "sys"): "134"}))


class ApiTest(APITestCase):
    def setUp(self):
        cache.clear()  # rate limits are counted in the cache
        photos = tempfile.TemporaryDirectory()
        self.addCleanup(photos.cleanup)
        self.photos = Path(photos.name)
        settings = override_settings(
            MEDIA_ROOT=photos.name,
            PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],  # fast, for tests only
        )
        settings.enable()
        self.addCleanup(settings.disable)
        self.patient, self.patient_user = self.sign_up("salma", "patient")
        self.doctor, self.doctor_user = self.sign_up("dr-harith", "doctor")

    def sign_up(self, username, role):
        reply = APIClient().post(
            "/api/register", {"username": username, "password": PASSWORD, "name": username.title(), "role": role}
        )
        self.assertEqual(reply.status_code, 201, reply.data)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {reply.data['token']}")
        return client, User.objects.get(username=username)

    def ask(self, doctor=None):
        return (doctor or self.doctor).post("/api/links", {"code": self.patient_user.code})

    def connect(self):
        link = self.ask().data["id"]
        self.assertEqual(self.patient.post(f"/api/links/{link}/allow").status_code, 200)
        return link

    def send(self, data=None, client=None):
        reply = (client or self.patient).post("/api/records", data or capd(), format="json")
        self.assertEqual(reply.status_code, 201, reply.data)
        return reply.data["id"]


class AccountTest(ApiTest):
    def test_only_patients_get_a_code(self):
        self.assertEqual(len(self.patient.get("/api/me").data["code"]), 6)
        self.assertIsNone(self.doctor.get("/api/me").data["code"])

    def test_cannot_register_as_administrator(self):
        body = {"username": "x", "password": PASSWORD, "name": "X", "role": "patient", "is_staff": True}
        APIClient().post("/api/register", body)
        self.assertFalse(User.objects.get(username="x").is_staff)
        reply = APIClient().post("/api/register", {**body, "username": "y", "role": "admin"})
        self.assertEqual(reply.status_code, 400)

    def test_weak_password_refused(self):
        body = {"username": "x", "password": "12345678", "name": "X", "role": "patient"}
        self.assertIn("password", APIClient().post("/api/register", body).data)

    def test_login_and_logout(self):
        client = APIClient()
        self.assertEqual(client.post("/api/login", {"username": "salma", "password": "no"}).status_code, 400)
        token = client.post("/api/login", {"username": "salma", "password": PASSWORD}).data["token"]
        client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(client.get("/api/me").status_code, 200)
        self.assertEqual(client.post("/api/logout").status_code, 204)
        self.assertEqual(client.get("/api/me").status_code, 401)

    def test_login_is_rate_limited(self):
        codes = [APIClient().post("/api/login", {"username": "salma", "password": "no"}).status_code for _ in range(11)]
        self.assertEqual(codes[-1], 429)

    def test_suspended_account_is_locked_out(self):
        User.objects.filter(pk=self.patient_user.pk).update(is_active=False)
        self.assertEqual(self.patient.get("/api/me").status_code, 401)

    def test_everything_needs_sign_in(self):
        record = self.send()
        for path in ["me", "links", "records", f"records/{record}", f"records/{record}/photo", "patients", "results"]:
            with self.subTest(path=path):
                self.assertEqual(APIClient().get(f"/api/{path}").status_code, 401)

    def test_delete_account_removes_records_and_photos(self):
        record = self.send()
        self.patient.put(f"/api/records/{record}/photo", {"photo": picture()}, format="multipart")
        self.assertEqual(len(list(self.photos.iterdir())), 1)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.patient.delete("/api/me").status_code, 204)
        self.assertFalse(Record.objects.exists())
        self.assertEqual(list(self.photos.iterdir()), [])


class AccessTest(ApiTest):
    def readable(self, client, record):
        """Every way a doctor could reach this patient's data."""
        patient = self.patient_user.pk
        return {
            "list": bool(client.get("/api/records").data["results"]),
            "record": client.get(f"/api/records/{record}").status_code == 200,
            "photo": client.get(f"/api/records/{record}/photo").status_code == 200,
            "trends": client.get(f"/api/patients/{patient}/trends").status_code == 200,
            "patients": bool(client.get("/api/patients").data),
            "results": bool(client.get("/api/results").data["photos"]),
            "review": client.post(f"/api/records/{record}/review").status_code == 200,
            "question": client.post(f"/api/records/{record}/question", {"text": "?"}).status_code == 200,
        }

    def assert_access(self, client, record, expected):
        self.assertEqual(set(self.readable(client, record).values()), {expected}, self.readable(client, record))

    def test_access_follows_the_patients_decision(self):
        record = self.send()
        self.patient.put(f"/api/records/{record}/photo", {"photo": picture()}, format="multipart")
        self.assert_access(self.doctor, record, False)
        link = self.ask().data["id"]
        self.assert_access(self.doctor, record, False)
        self.patient.post(f"/api/links/{link}/allow")
        self.assert_access(self.doctor, record, True)
        other, _ = self.sign_up("dr-other", "doctor")
        self.assert_access(other, record, False)
        self.patient.post(f"/api/links/{link}/stop")
        self.assert_access(self.doctor, record, False)

        # Asking again needs a new decision, and the history is kept.
        self.assertEqual(self.ask().status_code, 201)
        self.assert_access(self.doctor, record, False)
        history = self.patient.get("/api/links").data[0]["history"]
        self.assertEqual([h["status"] for h in history], ["pending", "active", "revoked", "pending"])

    def test_suspended_patient_is_hidden(self):
        self.connect()
        record = self.send()
        User.objects.filter(pk=self.patient_user.pk).update(is_active=False)
        self.assert_access(self.doctor, record, False)

    def test_only_the_patient_decides(self):
        link = self.ask().data["id"]
        self.assertEqual(self.doctor.post(f"/api/links/{link}/allow").status_code, 403)
        other, _ = self.sign_up("other", "patient")
        self.assertEqual(other.post(f"/api/links/{link}/allow").status_code, 404)
        self.assertEqual(CareLink.objects.get().status, "pending")

    def test_decisions_follow_the_state(self):
        link = self.ask().data["id"]
        self.assertEqual(self.ask().status_code, 409)
        self.assertEqual(self.patient.post(f"/api/links/{link}/stop").status_code, 409)
        self.assertEqual(self.patient.post(f"/api/links/{link}/decline").status_code, 200)
        self.assertEqual(self.patient.post(f"/api/links/{link}/allow").status_code, 409)

    def test_codes(self):
        self.assertEqual(self.doctor.post("/api/links", {"code": "ZZZZZZ"}).status_code, 400)
        self.assertEqual(self.patient.post("/api/links", {"code": self.patient_user.code}).status_code, 403)
        old = self.patient_user.code
        self.patient.post("/api/me/code")
        self.assertEqual(self.doctor.post("/api/links", {"code": old}).status_code, 400)
        new = User.objects.get(pk=self.patient_user.pk).code
        self.assertEqual(self.doctor.post("/api/links", {"code": f" {new[:3].lower()} {new[3:]}"}).status_code, 201)

    def test_patients_cannot_reach_each_other(self):
        record = self.send()
        other, _ = self.sign_up("other", "patient")
        self.assertEqual(other.get(f"/api/records/{record}").status_code, 404)
        self.assertEqual(other.get("/api/records", {"patient": self.patient_user.pk}).data["results"], [])
        self.assertEqual(other.get(f"/api/patients/{self.patient_user.pk}/trends").status_code, 404)
        self.assertEqual(other.post(f"/api/records/{record}/ease", {"ease": 1}).status_code, 404)
        reply = other.put(f"/api/records/{record}/photo", {"photo": picture()}, format="multipart")
        self.assertEqual(reply.status_code, 404)

    def test_administrator_sees_totals_but_no_records(self):
        record = self.send()
        admin, user = APIClient(), User.objects.create_superuser("boss", password=PASSWORD)
        admin.force_authenticate(user)
        self.assertEqual(admin.get(f"/api/records/{record}").status_code, 404)
        self.assertEqual(admin.get("/api/results").data["photos"][0]["records"], 1)

    def test_patient_sees_who_opened_the_record(self):
        self.connect()
        record = self.send()
        self.patient.get(f"/api/records/{record}")
        self.doctor.get(f"/api/records/{record}")
        log = self.patient.get("/api/me/access-log").data["results"]
        self.assertEqual([(e["doctor_name"], e["action"]) for e in log], [("Dr-Harith", "record")])


class RecordTest(ApiTest):
    def refused(self, data):
        reply = self.patient.post("/api/records", data, format="json")
        self.assertEqual(reply.status_code, 400, reply.data)
        self.assertFalse(Record.objects.exists())
        return str(reply.data)

    def test_send_and_read_back(self):
        record = self.patient.get(f"/api/records/{self.send()}").data
        self.assertEqual((record["date"], record["status"], record["uf"]), ("2026-12-20", "sent", 250))
        self.assertEqual(record["mismatches"], [{"group": 1, "calculated": 100, "written": 130}])

    def test_correction_keeps_what_was_read(self):
        data = vitals()
        data["readings"][1] = field("sys", "١٣٤", raw="184", state="unsure", checked=True)
        self.send(data)
        reading = Reading.objects.get(key="sys")
        self.assertEqual((reading.raw, reading.value, reading.state), ("184", "134", "unsure"))

    def test_uncertain_values_must_be_checked(self):
        for state in ["unsure", "unreadable"]:
            data = vitals()
            data["readings"][1] = field("sys", "134", state=state)
            self.assertIn("has not checked", self.refused(data))

    def test_bad_submissions(self):
        date = field("date", "2026-12-20")
        for items, message in [
            ([field("sys", "134")], "date: required"),
            ([date], "at least one reading"),
            ([date, field("sys", "abc")], "Use a number"),
            ([date, field("sugar", "5")], "not a field"),
            ([date, field("fill_volume", "2000", group=0)], "not a field"),
            ([date, field("sys", "134"), field("sys", "135")], "sent twice"),
        ]:
            with self.subTest(message=message):
                self.assertIn(message, self.refused({"kind": "vitals", "how": "live", "readings": items}))
        self.refused({**vitals(), "how": "typed"})  # typed, yet claims something was read
        self.refused({**capd(), "readings": [date, field("uf", "1", group=8)]})

    def test_client_cannot_set_protected_fields(self):
        self.send({**vitals(), "status": "reviewed", "patient": self.doctor_user.pk, "date": "2000-01-01"})
        record = Record.objects.get()
        self.assertEqual((record.status, record.patient, str(record.date)), ("sent", self.patient_user, "2026-12-20"))

    def test_sending_twice_makes_one_record(self):
        data = capd(client_id=str(uuid.uuid4()))
        first = self.send(data)
        again = self.patient.post("/api/records", data, format="json")
        self.assertEqual((again.status_code, again.data["id"]), (200, first))
        other, _ = self.sign_up("other", "patient")
        self.assertNotEqual(self.send(data, other), first)

    def test_doctor_cannot_send_records(self):
        self.assertEqual(self.doctor.post("/api/records", capd(), format="json").status_code, 403)

    def test_filters(self):
        self.send(capd("2026-12-18"))
        self.send(vitals("2026-12-20"))
        for query, count in [({"kind": "capd"}, 1), ({"since": "2026-12-19"}, 1), ({"until": "2026-12-20"}, 2)]:
            self.assertEqual(self.patient.get("/api/records", query).data["count"], count)
        self.assertEqual(self.patient.get("/api/records", {"since": "soon"}).status_code, 400)

    def test_photo_is_kept_as_sent_and_cannot_be_replaced(self):
        url = f"/api/records/{self.send()}/photo"
        self.assertEqual(self.patient.get(url).status_code, 404)
        photo = picture()
        original = photo.read()
        photo.seek(0)
        self.assertEqual(self.patient.put(url, {"photo": photo}, format="multipart").status_code, 204)
        reply = self.patient.get(url)
        self.assertEqual(b"".join(reply.streaming_content), original)
        self.assertEqual((reply["Content-Type"], reply["Cache-Control"]), ("image/jpeg", "private, no-store"))
        self.assertEqual(self.patient.put(url, {"photo": picture()}, format="multipart").status_code, 409)

    def test_bad_photos(self):
        url = f"/api/records/{self.send()}/photo"
        cut = SimpleUploadedFile("a.jpg", picture().read()[:200], content_type="image/jpeg")
        page = SimpleUploadedFile("a.jpg", b"<script>", content_type="image/jpeg")
        for photo in [cut, page, picture("GIF")]:
            self.assertEqual(self.patient.put(url, {"photo": photo}, format="multipart").status_code, 400)
        with override_settings(MAX_PHOTO_BYTES=10):
            self.assertEqual(self.patient.put(url, {"photo": picture()}, format="multipart").status_code, 400)
        self.assertEqual(self.patient.put(url, {}, format="multipart").status_code, 400)


class ReviewTest(ApiTest):
    def test_question_answer_review(self):
        self.connect()
        url = f"/api/records/{self.send()}"
        before = list(Reading.objects.values())
        self.assertEqual(self.patient.post(f"{url}/answer", {"text": "x"}).status_code, 409)
        self.assertEqual(self.doctor.post(f"{url}/question", {"text": ""}).status_code, 400)
        self.assertEqual(self.doctor.post(f"{url}/question", {"text": "Was it cloudy?"}).data["status"], "question")
        self.assertEqual(self.doctor.get("/api/patients").data[0]["to_review"], 0)
        self.assertEqual(self.patient.post(f"{url}/answer", {"text": "No"}).data["status"], "answered")
        self.assertEqual(self.doctor.get("/api/patients").data[0]["to_review"], 1)
        record = self.doctor.post(f"{url}/review").data
        self.assertEqual(record["status"], "reviewed")
        self.assertEqual(
            [(m["type"], m["author_name"]) for m in record["messages"]],
            [("question", "Dr-Harith"), ("answer", "Salma"), ("reviewed", "Dr-Harith")],
        )
        self.assertEqual(list(Reading.objects.values()), before)

    def test_patient_cannot_review(self):
        self.assertEqual(self.patient.post(f"/api/records/{self.send()}/review").status_code, 403)

    def test_trends(self):
        self.connect()
        self.send(vitals("2026-12-20"))
        self.send(capd("2026-12-19"))
        self.send(capd("2026-12-18"))
        trends = self.doctor.get(f"/api/patients/{self.patient_user.pk}/trends").data
        self.assertEqual([(str(p["date"]), p["ml"]) for p in trends["uf"]], [("2026-12-18", 250), ("2026-12-19", 250)])
        self.assertEqual((trends["blood_pressure"][0]["systolic"], trends["weight"][0]["kg"]), (134, 71.8))

    def test_results(self):
        data = vitals(seconds=40)
        data["readings"][1] = field("sys", "134", raw="184")
        data["readings"][2] = field("dia", "82", raw=None, state="absent")
        record = self.send(data)
        self.send(vitals(how="prepared"))
        self.assertEqual(self.patient.post(f"/api/records/{record}/ease", {"ease": 1}).status_code, 200)
        results = self.patient.get("/api/results").data
        self.assertEqual(
            results["photos"],
            [{"kind": "vitals", "digits": "western", "records": 1, "unchanged": 2, "corrected": 1, "missed": 1}],
        )
        self.assertEqual((results["median_seconds"], results["ease"]["easy"]), (40, 1))
