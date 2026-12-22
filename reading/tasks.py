from celery import shared_task

from . import services


@shared_task(name="reading.requeue_stalled")
def requeue_stalled():
    services.requeue_stalled()
