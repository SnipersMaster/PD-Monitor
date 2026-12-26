import csv
import io
from datetime import datetime, timedelta
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import override_settings
from django.utils import timezone

from accounts.models import User
from audit.models import SystemEvent
from reading.models import ReadingJob
from records.models import Photo
from reports import data
from reports.tasks import check_health

from .base import Base


class TrendTests(Base):
    def setUp(self):
        super().setUp()
        self.p, doc = self.patient(), self.doctor()
        self.link(self.p, doc)
        self.c, self.d = self.api(self.p.user), self.api(doc)
        self.base = f"/api/v1/patients/{self.p.pk}"

    def test_only_confirmed_values(self):
        self.sent(self.c, day="2026-12-01", values=[*self.CAPD, {"key": "body_weight", "value": "70.5"}])
        self.typed(self.c, day="2026-12-02")
        self.sent(self.c, "measurement", day="2026-12-03", values=[
            {"key": "bp_systolic", "value": "130"}, {"key": "bp_diastolic", "value": "80"}])
        found = self.ok(self.d.get(f"{self.base}/trends"))
        self.assertEqual([(str(p["date"]), p["ml"]) for p in found["ultrafiltration"]], [("2026-12-01", 250)])
        self.assertEqual([p["value"] for p in found["weight"]], [70.5])
        self.assertEqual([(p["systolic"], p["diastolic"]) for p in found["blood_pressure"]], [(130, 80)])
        later = self.ok(self.d.get(f"{self.base}/trends?since=2026-12-02"))
        self.assertEqual(later["ultrafiltration"], [])

    def test_export(self):
        self.sent(self.c, day="2026-12-01", values=[
            *self.CAPD, {"key": "capd_solution_type", "number": 1, "value": "=HYPERLINK(1)"}])
        response = self.d.get(f"{self.base}/export")
        rows = list(csv.DictReader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[-1]["confirmed_by_role"], "patient")
        self.assertIn("'=HYPERLINK(1)", [r["value"] for r in rows])

    def test_safe_cells(self):
        for text, safe in (("-120", "-120"), ("+1.5", "+1.5"), ("-1+1", "'-1+1"), ("@x", "'@x"), (None, "")):
            self.assertEqual(data.safe_cell(text), safe)


class HealthTests(Base):
    def test_review_target_skips_the_weekend(self):
        zone = timezone.get_current_timezone()
        thursday = datetime(2026, 12, 17, 15, 0, tzinfo=zone)
        self.assertEqual(data.review_due(thursday).date().isoformat(), "2026-12-21")  # Sunday, Monday

    def test_waiting_photos_and_backups_raise_events_once(self):
        client = self.api(self.patient().user)
        self.with_photo(client, [])
        ReadingJob.objects.update(status="queued", queued_at=timezone.now() - timedelta(hours=1))
        for _i in range(2):
            check_health()
        self.assertEqual(sorted(SystemEvent.objects.values_list("kind", flat=True)), ["backup_missing", "photo_queue_slow"])

    def test_health_and_metrics(self):
        client = self.client
        self.assertEqual(client.get("/health/live").status_code, 200)
        self.assertEqual(client.get("/health/ready").json()["status"], "ok")
        self.assertEqual(client.get("/metrics").status_code, 404)
        call_command("report_backup", "done")
        with override_settings(METRICS_TOKEN="t"):
            self.assertEqual(client.get("/metrics").status_code, 404)
            text = client.get("/metrics", headers={"Authorization": "Bearer t"}).content.decode()
        self.assertIn("pd_photo_jobs_waiting 0.0", text)
        self.assertIn("pd_requests_total", text)
        self.assertRegex(text, r"pd_backup_last_timestamp_seconds [1-9]")

    def test_counts(self):
        client = self.api(self.patient().user)
        url = self.with_photo(client, [("capd_date", 0, "2026-12-01", .99), ("capd_fill_volume", 1, "2000", .99),
                                       ("capd_drain_volume", 1, "2300", .99)])
        self.ok(client.patch(f"{url}/values", {"values": [
            {"key": "capd_drain_volume", "number": 1, "value": "2200"}]}, format="json"))
        self.ok(client.post(f"{url}/confirm", {"warnings_seen": True}, format="json"))
        fields = {f["field"]: f for f in data.reading_stats()["fields"]}
        self.assertEqual((fields["Fill volume"]["right_percent"], fields["Drain volume"]["wrong_unflagged"]), (100, 1))
        self.assertEqual(data.overview()["sent_this_week"], 1)
        self.assertEqual(data.overview()["photo_count"], Photo.objects.count())


class DemoTests(Base):
    def test_only_a_trial_or_local_work_gets_the_made_up_people(self):
        with self.assertRaises(CommandError):
            call_command("demo", stdout=io.StringIO())
        with override_settings(TRIAL=True), patch("records.management.commands.demo.PASSWORD", "chosen for this trial"):
            out = io.StringIO()
            call_command("demo", stdout=out)
        self.assertNotIn("chosen", out.getvalue())  # the log of a trial must not hold its password
        self.assertTrue(User.objects.get(contact="patient1@example.com").check_password("chosen for this trial"))
