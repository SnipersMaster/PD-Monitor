from celery import shared_task

from . import services


@shared_task(name="care.expire_old_requests")
def expire_old_requests():
    services.expire_old_requests()
