"""The photo-reading worker. It runs apart from Django: it knows the queue and the internal address,
but has no database password and needs no internet access.

    celery -A reader.worker worker -Q photos
"""

import os

import requests
from celery import Celery

app = Celery("reader", broker=os.environ.get("REDIS_URL", "memory://"))
app.conf.update(
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_time_limit=240,
)
BACKEND = os.environ.get("INTERNAL_API_URL", "http://localhost:8000").rstrip("/")


@app.task(name="reader.read_photo", autoretry_for=(requests.ConnectionError, requests.Timeout), retry_backoff=5,
          max_retries=5)
def read_photo(job_id, token):
    from .engine import Unreadable, read_picture

    session, base = requests.Session(), f"{BACKEND}/internal/reading/{job_id}"
    session.headers["Authorization"] = f"Job {token}"
    job = session.post(f"{base}/start", timeout=30)
    if job.status_code == 404:
        return  # finished, given up on or discarded meanwhile
    job.raise_for_status()
    photo = session.get(f"{base}/photo", timeout=60)
    photo.raise_for_status()
    try:
        result = read_picture(photo.content, job.json()["layout"])
    except Unreadable as error:
        session.post(f"{base}/failure", json={"error": str(error), "again": False}, timeout=30).raise_for_status()
    except Exception as error:
        session.post(f"{base}/failure", json={"error": type(error).__name__, "again": True}, timeout=30).raise_for_status()
        raise
    else:
        session.post(f"{base}/result", json=result, timeout=30).raise_for_status()
