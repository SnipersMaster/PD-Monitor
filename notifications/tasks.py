from celery import shared_task

from . import send


@shared_task(name="notifications.deliver")
def deliver(delivery_id):
    send.attempt(delivery_id)


@shared_task(name="notifications.retry_deliveries")
def retry_deliveries():
    send.retry_waiting()


@shared_task(name="notifications.remind_unread_questions")
def remind_unread_questions():
    send.remind_unread_questions()
