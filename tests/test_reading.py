from datetime import timedelta
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone

from reading.models import ExtractionProfile, ReadingJob
from reading.services import requeue_stalled
from records.models import Observation, Submission

from .base import Base, accounts, picture

RESULT = {"engine": "test", "engine_version": "0", "quality": {}, "lines": [], "seconds": 0.5,
          "fields": [{"key": "bp_systolic", "number": 0, "raw": "134", "confidence": 0.99}]}


@override_settings(CELERY_TASK_ALWAYS_EAGER=False)
class WorkerTests(Base):
    """What the worker does over the internal address, with the queue replaced by a list."""

    def setUp(self):
        super().setUp()
        self.queue = []
        patcher = patch("reading.services.current_app.send_task",
                        lambda name, args, queue: self.queue.append(args))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.c = self.api(self.patient().user)
        self.url = f"/api/v1/submissions/{self.start(self.c, 'measurement')['id']}"
        self.ok(self.c.post(f"{self.url}/photos", {"category": "blood_pressure", "photo": picture()},
                            format="multipart"), 201)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.ok(self.c.post(f"{self.url}/read"))["status"], "processing")

    def call(self, step, body=None, token=None):
        job, own = self.queue[-1]
        client = self.api()
        client.credentials(HTTP_AUTHORIZATION=f"Job {token or own}")
        url = f"/internal/reading/{job}/{step}"
        with self.captureOnCommitCallbacks(execute=True):
            return client.get(url) if step == "photo" else client.post(url, body or {}, format="json")

    def test_a_job_from_start_to_end(self):
        self.assertIn("labels", self.ok(self.call("start"))["layout"])
        self.assertEqual(self.call("photo").status_code, 200)
        self.ok(self.call("result", RESULT), 204)
        self.assertEqual(self.ok(self.c.get(self.url))["status"], "awaiting_confirmation")
        # The token is spent, so the worker cannot come back for the photo or change the result.
        for step in ("start", "photo", "result"):
            self.assertEqual(self.call(step, RESULT).status_code, 404)
        self.assertEqual(Observation.objects.count(), 1)

    def test_wrong_tokens(self):
        for token in ("x", ReadingJob.objects.get().token_hash):
            self.assertEqual(self.call("photo", token=token).status_code, 404)
        _session, tokens = accounts.start_api_session(self.user("admin"))
        self.assertEqual(self.call("photo", token=tokens["access"]).status_code, 404)

    def test_tries_three_times_then_gives_the_form(self):
        for attempt in (1, 2, 3):
            self.assertEqual(ReadingJob.objects.get(pk=self.queue[-1][0]).attempt, attempt)
            self.ok(self.call("failure", {"error": "Boom", "again": True}), 204)
        self.assertEqual(len(self.queue), 3)
        self.assertEqual(Submission.objects.get().status, "awaiting_confirmation")

    def test_a_lost_job_is_queued_again(self):
        self.call("start")
        requeue_stalled()
        self.assertEqual(len(self.queue), 1)
        ReadingJob.objects.update(started_at=timezone.now() - timedelta(hours=1))
        with self.captureOnCommitCallbacks(execute=True):
            requeue_stalled()
        self.assertEqual(len(self.queue), 2)

    def test_malformed_results_are_refused(self):
        self.assertEqual(self.call("result", {**RESULT, "fields": [{"key": "x"}]}).status_code, 400)


class ProfileTests(Base):
    def test_every_layout_names_real_fields(self):
        from records.models import FieldDefinition

        known = set(FieldDefinition.objects.values_list("key", flat=True))
        for profile in ExtractionProfile.objects.all():
            layout = profile.layout
            keys = [*layout.get("labels", {}), *layout.get("patterns", {}), *layout.get("table", {}).get("columns", {})]
            for key in keys:
                with self.subTest(profile=profile.name, key=key):
                    self.assertTrue(key in known or f"capd_{key}" in known)

